"""todo_md - a reader of the todo-md format, standard library only.

`read(text, profile, sections=(), exists=None)` reads one file. The other names are the parts of a line a writer
uses to change one part and keep every other byte. See README.md beside this package.
"""
from .reader import (  # noqa: F401
    AGENT, AUTHOR_LEAD, COLON_KINDS, FORMAT, ID_DIGITS, NOTE_KINDS, PRIORITY_LETTERS, PRIORITY_WORDS, PROFILES, STATES,
    after_ids, author_start, box_of, bracket_words, classify_link, clean, code_spans, feature_head, feature_id_end,
    find_former_stamp, find_stamp, find_token, group_of, has_stamp_or_token, id_start, is_author, is_feature_id, is_id,
    item_id_of, lead_spans, links_in, masked, norm_priority, note_kind, plain_count, raw_text, read, record_folder,
    rule_line, serves_id, split_entry_text, stable_key, stamp_date, stamp_digits, starts_with_scheme, strip_lead,
    sub_item_ok, sub_split, take_tags, trailing_author, trailing_id, undated, with_priority, without_id, without_tail,
    word_spans, words_of,
)
from . import blocks  # noqa: F401

__version__ = FORMAT
