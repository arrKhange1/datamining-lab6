"""Простая очистка текста для LDA/NMF."""

import re

# короткий список стоп-слов (en+ru), без тяжёлых зависимостей
STOP = {
    "a", "an", "the", "and", "or", "to", "of", "in", "on", "for", "with", "is", "are",
    "was", "were", "be", "this", "that", "it", "as", "at", "by", "from", "we", "you",
    "they", "he", "she", "i", "my", "our", "your", "not", "no", "yes", "do", "does",
    "did", "have", "has", "had", "will", "can", "but", "if", "so", "just", "about",
    "и", "в", "во", "не", "что", "он", "на", "я", "с", "со", "как", "а", "то", "все",
    "она", "так", "его", "но", "да", "ты", "к", "у", "же", "вы", "за", "бы", "по",
    "только", "ее", "мне", "было", "вот", "от", "меня", "еще", "нет", "о", "из",
    "ему", "теперь", "когда", "даже", "ну", "вдруг", "ли", "если", "уже", "или",
    "ни", "быть", "был", "него", "до", "вас", "нибудь", "опять", "уж", "вам",
}


def clean_text(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"http\S+", " ", text)
    text = re.sub(r"[^a-zа-яё0-9\s]", " ", text)
    tokens = [t for t in text.split() if len(t) > 2 and t not in STOP]
    return " ".join(tokens)


def tokenize(text: str):
    return clean_text(text).split()
