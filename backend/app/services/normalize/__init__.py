"""Cleaning of phones, names, courses and districts. Pure functions, no database access."""

from app.services.normalize.dictionary import (
    COURSE_NOISE,
    DISTRICT_NOISE,
    DictEntry,
    DictionaryIndex,
    DictMatch,
    normalize_text,
)
from app.services.normalize.names import (
    SAME_FATHER_BONUS,
    NameWords,
    ParsedName,
    father_similarity,
    fold_word,
    name_similarity,
    parse_name,
    same_person_key,
    words_similarity,
)
from app.services.normalize.phone import PhoneValue, format_phone, mask_phone, normalize_phone, split_phones
from app.services.normalize.translit import to_latin

__all__ = [
    "COURSE_NOISE",
    "DISTRICT_NOISE",
    "SAME_FATHER_BONUS",
    "DictEntry",
    "DictMatch",
    "DictionaryIndex",
    "NameWords",
    "ParsedName",
    "PhoneValue",
    "father_similarity",
    "fold_word",
    "format_phone",
    "mask_phone",
    "name_similarity",
    "normalize_phone",
    "normalize_text",
    "parse_name",
    "same_person_key",
    "split_phones",
    "to_latin",
    "words_similarity",
]
