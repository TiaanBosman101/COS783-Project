import re
from collections import Counter

STOPWORDS = {
    'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'had',
    'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his',
    'how', 'its', 'may', 'new', 'now', 'old', 'see', 'two', 'way', 'who',
    'did', 'let', 'put', 'say', 'she', 'too', 'use', 'that', 'this', 'with',
    'from', 'have', 'been', 'will', 'your', 'they', 'what', 'when', 'were',
    'than', 'them', 'then', 'into', 'also', 'each', 'which', 'their', 'there',
    'about', 'would', 'could', 'should', 'these', 'those', 'other', 'more',
    'some', 'such', 'only', 'over', 'after', 'before', 'between', 'through',
}


def chunk_text(text, words_per_chunk=150):
    words = text.split()
    if not words:
        return []
    chunks = []
    for i in range(0, len(words), words_per_chunk):
        chunk = ' '.join(words[i:i + words_per_chunk])
        if chunk.strip():
            chunks.append(chunk.strip())
    return chunks


def extract_keywords(text, max_keywords=40):
    if not text or not text.strip():
        return []

    words = re.findall(r'\b[a-z][a-z0-9\-]{2,}\b', text.lower())
    filtered = [w for w in words if w not in STOPWORDS and not w.isdigit()]

    counts = Counter(filtered)
    for i in range(len(filtered) - 1):
        bigram = f'{filtered[i]} {filtered[i + 1]}'
        counts[bigram] += 1

    return [term for term, _ in counts.most_common(max_keywords)]


def searchable_phrases(text, max_keywords=40):
    """Keywords plus text chunks used as semantic search targets."""
    keywords = extract_keywords(text, max_keywords=max_keywords)
    chunks = chunk_text(text)
    phrases = list(keywords)
    for chunk in chunks[:5]:
        if chunk not in phrases:
            phrases.append(chunk)
    return phrases
