"""Cleaning of phones, names, courses and districts. Pure functions, no database access."""

from app.services.normalize.dictionary import (
    COURSE_NOISE,
    DISTRICT_NOISE,
    DictEntry,
    DictionaryIndex,
    DictMatch,
    normalize_text,
)
from app.services.normalize.names import ParsedName, fold_word, name_similarity, parse_name, same_person_key
from app.services.normalize.phone import PhoneValue, format_phone, mask_phone, normalize_phone, split_phones
from app.services.normalize.translit import to_latin

__all__ = [
    "COURSE_NOISE",
    "DISTRICT_NOISE",
    "DictEntry",
    "DictMatch",
    "DictionaryIndex",
    "ParsedName",
    "PhoneValue",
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
]
