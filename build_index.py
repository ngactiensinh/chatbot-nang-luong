# -*- coding: utf-8 -*-
"""
build_index.py - CHẠY TRÊN MÁY TÍNH CỦA BẠN (không chạy trên Streamlit Cloud)

Đọc toàn bộ tài liệu quy định trong thư mục tai_lieu/, cắt đoạn, tạo embedding
bằng model multilingual-e5-small rồi lưu ra:
    data/chunks.json   (nội dung từng đoạn + tên file nguồn)
    data/vectors.npy   (vector embedding, 384 chiều, đã chuẩn hóa)

Cách dùng:
    pip install sentence-transformers python-docx pypdf numpy
    python build_index.py

Mỗi lần thêm/sửa tài liệu quy định thì chạy lại file này, rồi commit
thư mục data/ lên GitHub.
"""
import json
import re
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

THU_MUC_TAI_LIEU = Path("Tai_lieu")
THU_MUC_DATA = Path("data")
TEN_MODEL = "intfloat/multilingual-e5-small"
DO_DAI_DOAN = 900      # số ký tự mỗi đoạn
DO_CHONG_LAN = 150     # số ký tự chồng giữa 2 đoạn liền nhau


def doc_file(path: Path) -> str:
    duoi = path.suffix.lower()
    if duoi in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="ignore")
    if duoi == ".docx":
        from docx import Document
        doc = Document(str(path))
        dong = [p.text for p in doc.paragraphs]
        for bang in doc.tables:
            for hang in bang.rows:
                dong.append(" | ".join(o.text.strip() for o in hang.cells))
        return "\n".join(dong)
    if duoi == ".pdf":
        from pypdf import PdfReader
        return "\n".join((trang.extract_text() or "") for trang in PdfReader(str(path)).pages)
    return ""


def cat_doan(van_ban: str) -> list[str]:
    """Cắt theo đoạn văn, gom lại cho đủ độ dài, có chồng lấn để không mất ngữ cảnh."""
    van_ban = re.sub(r"[ \t]+", " ", van_ban)
    cac_doan_goc = [d.strip() for d in re.split(r"\n\s*\n|\n", van_ban) if d.strip()]
    ket_qua, hien_tai = [], ""
    for d in cac_doan_goc:
        if len(hien_tai) + len(d) + 1 <= DO_DAI_DOAN:
            hien_tai = f"{hien_tai}\n{d}" if hien_tai else d
            continue
        if hien_tai:
            ket_qua.append(hien_tai)
            hien_tai = hien_tai[-DO_CHONG_LAN:] + "\n" + d
        else:
            hien_tai = d
        # đoạn quá dài thì cắt cứng
        while len(hien_tai) > DO_DAI_DOAN:
            ket_qua.append(hien_tai[:DO_DAI_DOAN])
            hien_tai = hien_tai[DO_DAI_DOAN - DO_CHONG_LAN:]
    if hien_tai.strip():
        ket_qua.append(hien_tai)
    return ket_qua


def main():
    files = sorted(p for p in THU_MUC_TAI_LIEU.rglob("*")
                   if p.suffix.lower() in (".txt", ".md", ".docx", ".pdf"))
    if not files:
        raise SystemExit(f"Không thấy tài liệu nào trong {THU_MUC_TAI_LIEU}/")

    chunks = []
    for f in files:
        noi_dung = doc_file(f)
        for i, doan in enumerate(cat_doan(noi_dung)):
            chunks.append({"source": f.name, "stt": i, "text": doan})
        print(f"  {f.name}: {sum(1 for c in chunks if c['source'] == f.name)} đoạn")

    print(f"Tổng: {len(chunks)} đoạn. Đang tạo embedding...")
    model = SentenceTransformer(TEN_MODEL, device="cpu")
    vectors = model.encode(
        [f"passage: {c['text']}" for c in chunks],   # e5 bắt buộc có tiền tố "passage: "
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=True,
    ).astype(np.float32)

    THU_MUC_DATA.mkdir(exist_ok=True)
    (THU_MUC_DATA / "chunks.json").write_text(
        json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    np.save(THU_MUC_DATA / "vectors.npy", vectors)
    print(f"Xong: data/chunks.json + data/vectors.npy ({vectors.shape[0]} x {vectors.shape[1]})")


if __name__ == "__main__":
    main()
