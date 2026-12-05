"""LinkedIn Learning: courses watched, completed, topics."""
from __future__ import annotations

import pandas as pd

from .common import top_words

STOP = {"and", "the", "for", "with", "to", "of", "in", "a", "an", "on", "your", "how", "using", "from",
        "essential", "training", "learning", "course", "introduction", "basics", "part", "tips"}


def summary(learning: pd.DataFrame) -> dict:
    """Headline counts for this area."""
    watched = learning["content_last_watched_date"].notna()
    done = learning["content_completed_at"].notna()
    return {"items": int(len(learning)), "watched": int(watched.sum()), "completed": int(done.sum()),
            "completion_rate": round(done.sum() / watched.sum() * 100, 1) if watched.sum() else None,
            "with_notes": int(learning["notes_taken"].fillna("").str.strip().replace("N/A", "").ne("").sum())}


def course_table(learning: pd.DataFrame) -> pd.DataFrame:
    """One row per course with a status: Completed / In progress / Not started."""
    t = pd.DataFrame({"title": learning["content_title"], "type": learning["content_type"],
                      "last_watched": learning["content_last_watched_date"],
                      "completed": learning["content_completed_at"]})
    t["status"] = "Not started"
    t.loc[t["last_watched"].notna(), "status"] = "In progress"
    t.loc[t["completed"].notna(), "status"] = "Completed"
    return t.sort_values("last_watched", ascending=False, na_position="last").reset_index(drop=True)


def topics(learning: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    """Most common words in course titles (what you study)."""
    return top_words(learning["content_title"], n, STOP)
