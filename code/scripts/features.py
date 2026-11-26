"""按整篇计算 config/features_v1.0.yaml 中冻结的 A、B 两组特征（实现版本 impl-1，2026-11-24）。
实现细节（特征清单本身不变，以下为操作化定义，记入 METHODS_NOTES）：
- 分词、词性、依存、分句：spaCy 3.7.5 en_core_web_sm；“词” = 含字母、非标点非空白的 token
A 组
- MTLD：双向平均，TTR 阈值 0.72，按小写词形
- lexical_density：实词（NOUN/PROPN/VERB/ADJ/ADV）/ 词
- mean_word_length：词的平均字符数
- low_frequency_word_ratio：wordfreq zipf < 3.0 的词所占比例（不含 PROPN，避免人名、地名音译干扰）
- mean_sentence_length / sentence_length_sd：每句词数的均值 / 总体标准差
- clauses_per_sentence：小句核心数 / 句数；小句核心 = dep ∈ {ROOT, ccomp, xcomp, advcl, relcl, acl, csubj, csubjpass, parataxis}，或 dep=conj 且 pos=VERB
- mean_dependency_distance：|i − head.i| 的均值（不含标点与 ROOT）
- readability：Flesch Reading Ease（textstat）
B 组
- connective_density：每 100 词中篇章连接词（CONNECTIVES 表，不含 and；多词短语按整体匹配）的个数
- pronoun_noun_ratio：PRON /（NOUN + PROPN）
- adjacent_sentence_lexical_overlap：相邻两句实词词元（NOUN/PROPN/VERB/ADJ，非停用词）集合的 Jaccard 均值
- adjacent_sentence_semantic_similarity：相邻两句 all-MiniLM-L6-v2 句向量余弦相似度的均值
- cross_paragraph_cohesion_chain_length：出现在 ≥2 个段落的实词词元，其所在段落数的均值；单段文本无定义（NaN）
"""
import re, statistics
from functools import lru_cache

CONNECTIVES = ['however', 'therefore', 'thus', 'hence', 'then', 'so', 'but', 'yet', 'although', 'though', 'because',
               'since', 'when', 'whenever', 'while', 'whereas', 'after', 'before', 'until', 'once', 'moreover',
               'furthermore', 'besides', 'meanwhile', 'finally', 'eventually', 'instead', 'otherwise', 'nevertheless',
               'nonetheless', 'still', 'also', 'thereupon', 'afterwards', 'consequently', 'accordingly', 'indeed',
               'as soon as', 'in fact', 'at last', 'at that time', 'as a result', 'even so', 'after that', 'in the end',
               'on the other hand', 'in addition', 'at once', 'so that', 'even though', 'as if', 'as though',
               'not long after', 'soon after', 'just then', 'at this', 'upon this', 'for this reason']
_CONN_RE = re.compile(r'\b(' + '|'.join(sorted((re.escape(c) for c in CONNECTIVES), key=len, reverse=True)) + r')\b', re.I)
CONTENT = {'NOUN', 'PROPN', 'VERB', 'ADJ', 'ADV'}
LEX = {'NOUN', 'PROPN', 'VERB', 'ADJ'}
CLAUSE_DEPS = {'ROOT', 'ccomp', 'xcomp', 'advcl', 'relcl', 'acl', 'csubj', 'csubjpass', 'parataxis'}
A = ['MTLD', 'lexical_density', 'mean_word_length', 'low_frequency_word_ratio', 'mean_sentence_length',
     'sentence_length_sd', 'clauses_per_sentence', 'mean_dependency_distance', 'readability']
B = ['connective_density', 'pronoun_noun_ratio', 'adjacent_sentence_lexical_overlap',
     'adjacent_sentence_semantic_similarity', 'cross_paragraph_cohesion_chain_length']


@lru_cache(1)
def nlp():
    import spacy
    return spacy.load('en_core_web_sm')


MINILM_REVISION = '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'


@lru_cache(1)
def encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', revision=MINILM_REVISION)   # 版本固定（审查待办 3，11-24）


def _mtld_one(words, thr=0.72):
    factors, types, n = 0.0, set(), 0
    for w in words:
        n += 1; types.add(w)
        if len(types) / n <= thr:
            factors += 1; types, n = set(), 0
    if n: factors += (1 - len(types) / n) / (1 - thr)
    return len(words) / factors if factors else float('nan')


def mtld(words): return (_mtld_one(words) + _mtld_one(words[::-1])) / 2


def paragraphs(text):
    paras = [re.sub(r'^\s*\**P\d+\.\**\s*', '', p).strip() for p in re.split(r'\n\s*\n|\n', text)]
    return [p for p in paras if p]


CONTRACTIONS = {"n't", "'s", "'m", "'re", "'ve", "'ll", "'d", "n’t", "’s", "’m", "’re", "’ve", "’ll", "’d"}


def merge_tokens(doc):
    """分词敏感性分析（ANALYSIS_PLAN_ADDENDUM 补充 2）：缩写并回前词；无空格相连的“词-连字符-词”合并为一个词。分句与依存沿用原解析。"""
    from spacy.util import filter_spans
    spans = []
    for t in doc:
        if t.i > 0 and t.text.lower() in CONTRACTIONS and doc[t.i - 1].whitespace_ == '':
            spans.append(doc[t.i - 1: t.i + 1])
        if t.text in ('-', '‐') and 0 < t.i < len(doc) - 1 and doc[t.i - 1].whitespace_ == '' and t.whitespace_ == '' \
           and doc[t.i - 1].is_alpha and doc[t.i + 1].is_alpha:
            spans.append(doc[t.i - 1: t.i + 2])
    # 连续的连字符链（a-b-c）逐步合并
    spans = filter_spans(spans)
    with doc.retokenize() as rt:
        for sp in spans: rt.merge(sp)
    return doc


def compute(text, merge=False, semantic=True):
    import textstat
    from wordfreq import zipf_frequency
    paras = paragraphs(text)
    docs = list(nlp().pipe(paras))
    if merge: docs = [merge_tokens(merge_tokens(d)) for d in docs]
    toks = [t for d in docs for t in d]
    words = [t for t in toks if any(c.isalpha() for c in t.text) and not t.is_punct and not t.is_space]
    sents = [s for d in docs for s in d.sents if any(any(c.isalpha() for c in t.text) for t in s)]
    slen = [sum(1 for t in s if any(c.isalpha() for c in t.text) and not t.is_punct) for s in sents]
    nw = len(words)
    f = {}
    wl_text = (lambda w: ''.join(c for c in w.text if c.isalpha())) if merge else (lambda w: w.text)
    f['MTLD'] = mtld([w.text.lower() for w in words])
    f['lexical_density'] = sum(w.pos_ in CONTENT for w in words) / nw
    f['mean_word_length'] = statistics.mean(len(wl_text(w)) for w in words)
    nonprop = [w for w in words if w.pos_ != 'PROPN']
    f['low_frequency_word_ratio'] = sum(zipf_frequency(w.text.lower(), 'en') < 3.0 for w in nonprop) / len(nonprop)
    f['mean_sentence_length'] = statistics.mean(slen)
    f['sentence_length_sd'] = statistics.pstdev(slen)
    f['clauses_per_sentence'] = sum(1 for t in toks if t.dep_ in CLAUSE_DEPS or (t.dep_ == 'conj' and t.pos_ == 'VERB')) / len(sents)
    dd = [abs(t.i - t.head.i) for t in toks if not t.is_punct and not t.is_space and t.dep_ != 'ROOT']
    f['mean_dependency_distance'] = statistics.mean(dd)
    f['readability'] = textstat.flesch_reading_ease(' '.join(paras))
    plain = ' '.join(paras)
    f['connective_density'] = 100 * len(_CONN_RE.findall(plain)) / nw
    nouns = sum(t.pos_ in ('NOUN', 'PROPN') for t in toks)
    f['pronoun_noun_ratio'] = sum(t.pos_ == 'PRON' for t in toks) / nouns if nouns else float('nan')
    lem = [{t.lemma_.lower() for t in s if t.pos_ in LEX and not t.is_stop} for s in sents]
    ov = [len(a & b) / len(a | b) for a, b in zip(lem, lem[1:]) if a | b]
    f['adjacent_sentence_lexical_overlap'] = statistics.mean(ov) if ov else float('nan')
    if len(sents) > 1 and semantic:
        import numpy as np
        e = encoder().encode([s.text for s in sents], normalize_embeddings=True, batch_size=64, show_progress_bar=False)
        f['adjacent_sentence_semantic_similarity'] = float(np.mean(np.sum(e[:-1] * e[1:], axis=1)))
    else:
        f['adjacent_sentence_semantic_similarity'] = float('nan')
    if len(docs) > 1:
        occ = {}
        for i, d in enumerate(docs):
            for t in d:
                if t.pos_ in LEX and not t.is_stop: occ.setdefault(t.lemma_.lower(), set()).add(i)
        ch = [len(v) for v in occ.values() if len(v) >= 2]
        f['cross_paragraph_cohesion_chain_length'] = statistics.mean(ch) if ch else 0.0
    else:
        f['cross_paragraph_cohesion_chain_length'] = float('nan')
    f['_words'] = nw; f['_sentences'] = len(sents); f['_paragraphs'] = len(docs)
    return f
