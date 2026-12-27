"""Page-local chunking and transparent BM25 ranking for one paper."""
from collections import Counter
from io import BytesIO
import math
import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
PAPERS = {"bert": ROOT / "papers/N19-1423.pdf", "sbert": ROOT / "papers/D19-1410.pdf"}
# General academic terms. No answers, paragraph numbers or page labels.
GLOSSARY = {
    "预训练": "pre training", "训练": "training train", "微调": "fine tuning",
    "语料": "corpus", "数据集": "dataset", "词表": "vocabulary", "大小": "size",
    "参数": "parameters", "模型": "model", "层数": "layers", "隐藏": "hidden",
    "注意力": "attention", "掩码": "mask masked", "遮盖": "mask",
    "随机": "random", "比例": "rate", "句子": "sentence", "下一句": "next sentence",
    "词数": "words", "词量": "words", "嵌入": "embeddings", "维度": "dimensions",
    "学习率": "learning rate", "批量": "batch size", "步数": "steps",
    "轮数": "epochs", "芯片": "chips", "序列": "sequence", "长度": "length",
    "池化": "pooling", "默认": "default", "策略": "strategy", "优化器": "optimizer",
    "距离": "distance", "三元组": "triplets triplet", "损失": "loss", "测试": "test",
    "相似": "similarity similar", "速度": "speed", "耗时": "time", "提升": "improvement",
    "推理": "inference", "相关系数": "correlation", "评价": "evaluation",
    "准确率": "accuracy", "摘要": "abstract", "作者": "university",
    "结论": "conclusion", "局限": "limitations", "回归": "regression",
    "维基百科": "wikipedia", "分类": "classification", "表格": "table"
}


def clean(text):
    text = unicodedata.normalize("NFKC", text).replace("\u00ad", "")
    text = re.sub(r"(?<=[a-zA-Z])-\s*\n(?=[a-z])", "", text)
    return " ".join(text.split())


def tokens(text):
    text = text.casefold()
    words = re.findall(r"[a-z0-9]+", text)
    for group in re.findall(r"[\u3400-\u9fff]+", text):
        words.extend(group[i:i+2] for i in range(max(1, len(group)-1)))
    return [w for w in words if w not in {"a", "is", "to", "of", "in", "the", "for", "on", "how", "what"}]


def chunk(text, size=600, overlap=110):
    """Do not cross page boundaries, even if the last chunk is short."""
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = max(text.rfind(mark, start + size//2, end) for mark in (". ", "。", "？"))
            if boundary >= 0:
                end = boundary + 1
            else:
                cut = text.rfind(" ", start + size//2, end)
                if cut >= 0:
                    end = cut
        yield text[start:end].strip()
        if end == len(text):
            break
        start = max(start + 1, end - overlap)


class Paper:
    def __init__(self, data):
        if not data.startswith(b"%PDF-") or len(data) > 16 * 1024**2:
            raise ValueError("请选择不超过 16 MB 的 PDF。")
        doc = PdfReader(BytesIO(data))
        if doc.is_encrypted or not 1 <= len(doc.pages) <= 120:
            raise ValueError("请使用未加密且不超过 120 页的 PDF。")
        self.data = data
        self.pages = [clean(page.extract_text() or "") for page in doc.pages]
        self.parts = [{"page": i, "text": part} for i, page in enumerate(self.pages, 1)
                      for part in chunk(page) if len(part) >= 12]
        if not self.parts:
            raise ValueError("没有可提取的文字。扫描件请先进行 OCR。")
        self.bags = [Counter(tokens(p["text"])) for p in self.parts]
        self.freq = Counter(term for bag in self.bags for term in bag)
        self.avg = sum(map(Counter.total, self.bags)) / len(self.bags) or 1

    def search(self, query, mode="rag", k=4):
        if mode == "head":
            return self.parts[:k]
        terms = set(tokens(query))
        if mode == "rag":
            for key, value in GLOSSARY.items():
                if key in query:
                    terms.update(value.split())
        weights = {t: math.log(1 + (len(self.bags) - self.freq[t] + .5) /
                               (self.freq[t] + .5)) for t in sorted(terms) if self.freq[t]}

        def score(bag):
            norm = 1.5 * (.25 + .75 * bag.total()/self.avg)
            return sum(w * bag[t] * 2.5 / (bag[t] + norm) for t, w in weights.items() if t in bag)

        ranked = sorted(enumerate(map(score, self.bags)), key=lambda pair: -pair[1])
        return [dict(self.parts[i], score=round(s, 3)) for i, s in ranked[:k] if s > 0]

