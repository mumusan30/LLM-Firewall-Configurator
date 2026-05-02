from pathlib import Path


TEXT_ENCODINGS = ("utf-8", "utf-8-sig", "gbk")


def read_document(file_path: str) -> str:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"找不到文件：{file_path}")

    if path.suffix.lower() == ".docx":
        return _read_docx(path)

    return _read_text(path)


def _read_docx(path: Path) -> str:
    try:
        import docx
    except Exception as error:
        raise RuntimeError(
            "读取 .docx 文件失败：当前环境中的 docx 依赖不可用，请确认安装的是 `python-docx`，"
            "并移除冲突的旧版 `docx` 包。"
        ) from error

    doc = docx.Document(path)
    extracted_text: list[str] = []

    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            extracted_text.append(paragraph.text.strip())

    for table in doc.tables:
        extracted_text.append("\n[数据规划表]")
        for row in table.rows:
            row_data = [cell.text.replace("\n", " ").strip() for cell in row.cells]
            extracted_text.append(" | ".join(row_data))
        extracted_text.append("\n")

    return "\n".join(extracted_text)


def _read_text(path: Path) -> str:
    last_error: UnicodeDecodeError | None = None

    for encoding in TEXT_ENCODINGS:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError as error:
            last_error = error

    if last_error is not None:
        raise last_error

    raise ValueError(f"无法读取文件：{path}")
