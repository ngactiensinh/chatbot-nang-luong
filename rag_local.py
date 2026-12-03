# -*- coding: utf-8 -*-
"""
rag_local.py - module tìm kiếm tài liệu quy định, chạy ngay trong app Streamlit.
Không gọi API nào, không tốn tiền.

Dùng trong app.py:
    from rag_local import tim_tai_lieu, ghep_ngu_canh

    ket_qua = tim_tai_lieu(cau_hoi, k=5)
    ngu_canh = ghep_ngu_canh(ket_qua)
    # rồi đưa ngu_canh vào prompt gửi cho model sinh câu trả lời
"""
import json
from pathlib import Path

import numpy as np
import streamlit as st

TEN_MODEL = "intfloat/multilingual-e5-small"
THU_MUC_DATA = Path(__file__).parent / "data"
DIEM_TOI_THIEU = 0.78   # e5 cho điểm khá cao; dưới mức này coi như không liên quan


@st.cache_resource(show_spinner="Đang nạp mô hình tìm kiếm (chỉ lần đầu)...")
def _nap_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(TEN_MODEL, device="cpu")


@st.cache_resource(show_spinner="Đang nạp tài liệu quy định...")
def _nap_chi_muc():
    chunks = json.loads((THU_MUC_DATA / "chunks.json").read_text(encoding="utf-8"))
    vectors = np.load(THU_MUC_DATA / "vectors.npy")
    if len(chunks) != len(vectors):
        raise RuntimeError("chunks.json và vectors.npy không khớp, hãy chạy lại build_index.py")
    return chunks, vectors


def tim_tai_lieu(cau_hoi: str, k: int = 5) -> list[dict]:
    """Trả về k đoạn tài liệu gần nghĩa nhất với câu hỏi, kèm điểm (0..1)."""
    chunks, vectors = _nap_chi_muc()
    q = _nap_model().encode(f"query: {cau_hoi}",   # e5 bắt buộc có tiền tố "query: "
                            normalize_embeddings=True).astype(np.float32)
    diem = vectors @ q                              # đã chuẩn hóa nên tích vô hướng = cosine
    top = np.argsort(-diem)[:k]
    return [{**chunks[i], "score": float(diem[i])} for i in top if diem[i] >= DIEM_TOI_THIEU]


def ghep_ngu_canh(ket_qua: list[dict]) -> str:
    if not ket_qua:
        return "(Không tìm thấy quy định liên quan trong tài liệu.)"
    return "\n\n".join(f"[Nguồn: {r['source']}]\n{r['text']}" for r in ket_qua)
