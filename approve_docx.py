import argparse
import json
import re
import sys
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree


DEFAULT_RULES = {
    "RequiredTexts": ["XXX公司名"],
    "ForbiddenTexts": ["示例禁用词", "错误公司名"],
    "MinTextLength": 20,
    "CheckHeadersFooters": True,
    "CheckComments": True,
}

WORD_NAMESPACE = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@dataclass
class CheckResult:
    file_path: Path
    issues: list[str]


def load_rules(config_path: Path) -> dict:
    rules = DEFAULT_RULES.copy()

    if config_path.exists():
        with config_path.open("r", encoding="utf-8-sig") as file:
            user_rules = json.load(file)
        rules.update(user_rules)

    rules["RequiredTexts"] = list(rules.get("RequiredTexts", []))
    rules["ForbiddenTexts"] = list(rules.get("ForbiddenTexts", []))
    rules["MinTextLength"] = int(rules.get("MinTextLength", 0))
    rules["CheckHeadersFooters"] = bool(rules.get("CheckHeadersFooters", True))
    rules["CheckComments"] = bool(rules.get("CheckComments", True))
    return rules


def iter_docx_files(folder: Path, recursive: bool) -> Iterable[Path]:
    pattern = "**/*.docx" if recursive else "*.docx"
    for file_path in sorted(folder.glob(pattern)):
        if file_path.is_file() and not file_path.name.startswith("~$"):
            yield file_path


def read_zip_text(docx_zip: zipfile.ZipFile, entry_name: str) -> str:
    try:
        with docx_zip.open(entry_name) as file:
            return file.read().decode("utf-8")
    except KeyError:
        return ""


def word_xml_to_text(xml_text: str) -> str:
    if not xml_text.strip():
        return ""

    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return ""

    parts: list[str] = []
    for node in root.iter():
        if node.tag == f"{WORD_NAMESPACE}t" and node.text:
            parts.append(node.text)
        elif node.tag == f"{WORD_NAMESPACE}tab":
            parts.append(" ")
        elif node.tag in {f"{WORD_NAMESPACE}br", f"{WORD_NAMESPACE}cr"}:
            parts.append("\n")

    return "".join(parts)


def docx_entry_names(docx_zip: zipfile.ZipFile, rules: dict) -> list[str]:
    names = ["word/document.xml", "word/footnotes.xml", "word/endnotes.xml"]

    if rules["CheckHeadersFooters"]:
        names.extend(
            name
            for name in docx_zip.namelist()
            if re.match(r"^word/(header|footer)\d+\.xml$", name)
        )

    if rules["CheckComments"]:
        names.append("word/comments.xml")

    return list(dict.fromkeys(names))


def read_docx_text(docx_path: Path, rules: dict) -> str:
    with zipfile.ZipFile(docx_path) as docx_zip:
        parts = [
            word_xml_to_text(read_zip_text(docx_zip, entry_name))
            for entry_name in docx_entry_names(docx_zip, rules)
        ]
    return "\n".join(parts)


def check_docx(docx_path: Path, rules: dict) -> CheckResult:
    issues: list[str] = []

    try:
        text = read_docx_text(docx_path, rules)
        normalized_text = re.sub(r"\s+", "", text)

        if len(normalized_text) < rules["MinTextLength"]:
            issues.append(
                "可读取文字过少，可能是空文档、扫描件图片文档，或文件格式异常。"
                f"当前可读取文字长度：{len(normalized_text)}"
            )

        for required_text in rules["RequiredTexts"]:
            if required_text not in text:
                issues.append(f"缺少必须包含的文字：{required_text}")

        for forbidden_text in rules["ForbiddenTexts"]:
            if forbidden_text in text:
                issues.append(f"包含禁止出现的文字：{forbidden_text}")

    except zipfile.BadZipFile:
        issues.append("文件不是有效的 docx 文件，或文件已损坏。")
    except Exception as error:
        issues.append(f"读取文件失败：{error}")

    return CheckResult(file_path=docx_path, issues=issues)


def default_report_path(folder: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return folder / f"docx_approval_report_{timestamp}.txt"


def write_report(results: list[CheckResult], folder: Path, rules: dict, output_path: Path) -> None:
    problem_results = [result for result in results if result.issues]
    passed_results = [result for result in results if not result.issues]

    lines = [
        "文档审批检查报告",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"检查文件夹：{folder}",
        f"检查文件数：{len(results)}",
        f"通过文件数：{len(passed_results)}",
        f"问题文件数：{len(problem_results)}",
        "",
        "审批规则：",
        f"- 必须包含文字：{'；'.join(rules['RequiredTexts']) or '无'}",
        f"- 禁止出现文字：{'；'.join(rules['ForbiddenTexts']) or '无'}",
        f"- 最小可读取文字长度：{rules['MinTextLength']}",
        "",
    ]

    if not results:
        lines.append("未找到任何 .docx 文件。")
    elif not problem_results:
        lines.append("所有文档均通过审批检查。")
    else:
        lines.append("发现的问题：")
        for result in problem_results:
            relative_path = result.file_path.relative_to(folder)
            lines.append("")
            lines.append(f"文件：{relative_path}")
            for index, issue in enumerate(result.issues, start=1):
                lines.append(f"  {index}. {issue}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8-sig")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="检查文件夹中的 docx 文档，并输出审批报告。")
    parser.add_argument("folder", help="存放 docx 文件的文件夹路径")
    parser.add_argument("-r", "--recursive", action="store_true", help="同时检查子文件夹")
    parser.add_argument("-o", "--output", help="指定输出报告路径")
    parser.add_argument("-c", "--config", help="指定审批规则 JSON 文件路径")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    folder = Path(args.folder).expanduser().resolve()
    if not folder.exists():
        print(f"错误：文件夹不存在：{folder}", file=sys.stderr)
        return 1
    if not folder.is_dir():
        print(f"错误：输入路径不是文件夹：{folder}", file=sys.stderr)
        return 1

    script_folder = Path(__file__).resolve().parent
    config_path = Path(args.config).resolve() if args.config else script_folder / "approval_rules.json"
    output_path = Path(args.output).resolve() if args.output else default_report_path(folder)

    try:
        rules = load_rules(config_path)
    except Exception as error:
        print(f"错误：读取规则文件失败：{error}", file=sys.stderr)
        return 1

    results = [check_docx(docx_path, rules) for docx_path in iter_docx_files(folder, args.recursive)]
    write_report(results, folder, rules, output_path)

    print(f"审批完成，报告已生成：{output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
