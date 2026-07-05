# 文档审批助手

这是一个 Python 小工具。你把多个 Word 文档放进同一个文件夹，然后把这个文件夹路径交给工具，它会自动检查里面的 `.docx` 文件，并把发现的问题统一写到一个 `.txt` 报告中。

## 文件说明

- `approve_docx.py`：主程序。
- `approval_rules.json`：审批规则配置文件。
- `README.md`：使用说明。

## 第一次使用

确认电脑已经安装 Python。打开命令行后输入：

```powershell
python --version
```

如果能看到版本号，例如 `Python 3.12.0`，就可以继续使用。

## 基本用法

在项目文件夹中运行：

```powershell
python approve_docx.py "D:\你的文档文件夹"
```

检查子文件夹：

```powershell
python approve_docx.py "D:\你的文档文件夹" --recursive
```

指定报告输出位置：

```powershell
python approve_docx.py "D:\你的文档文件夹" --output "D:\审批结果\report.txt"
```

指定另一份规则文件：

```powershell
python approve_docx.py "D:\你的文档文件夹" --config "D:\规则\approval_rules.json"
```

## 修改审批规则

打开 `approval_rules.json`，修改里面的文字即可：

```json
{
  "RequiredTexts": [
    "XXX公司名"
  ],
  "ForbiddenTexts": [
    "示例禁用词",
    "错误公司名"
  ],
  "MinTextLength": 20,
  "CheckHeadersFooters": true,
  "CheckComments": true
}
```

- `RequiredTexts`：文档必须包含的文字。
- `ForbiddenTexts`：文档禁止出现的文字。
- `MinTextLength`：可读取文字太少时，提示可能是空文档或扫描件。
- `CheckHeadersFooters`：是否检查页眉页脚。
- `CheckComments`：是否检查批注文字。

## 输出结果

报告会包含检查文件数、通过文件数、问题文件数，以及每个问题文件的具体问题。
