"""🎓 LinkedIn Learning."""
from __future__ import annotations

import streamlit as st

from lpa.analytics import common, learning
from ..components import bar, donut, empty, fmt_num, hero, kpis, picker, table


def render(ctx) -> None:
    """Draw the 🎓 LinkedIn Learning. page."""
    hero("🎓 Learning", "LinkedIn Learning courses you watched and completed.")
    lr = ctx.get("learning")
    if lr.empty:
        return empty("Learning.csv not loaded.")
    s = learning.summary(lr)
    kpis([("Courses", fmt_num(s["items"])), ("Watched", fmt_num(s["watched"])), ("Completed", fmt_num(s["completed"])),
          ("Completion rate", fmt_num(s["completion_rate"], 0, "%"))])
    t = learning.course_table(lr)
    l, r = st.columns(2)
    with l:
        bar(common.counts_by_period(ctx.period(t, "last_watched")["last_watched"], "MS"), "period", "count",
            "Courses watched per month")
    with r:
        donut(t["status"].value_counts().rename_axis("status").reset_index(name="n"), "status", "n", "Course status")
    bar(learning.topics(lr), "word", "count", "Topics you study (title words)", horizontal=True, height=420)
    status = picker("Show", ["All", "In progress", "Completed", "Not started"], "learn_status")
    table(t if status == "All" else t[t["status"] == status],
          column_config={"last_watched": st.column_config.DatetimeColumn(format="DD MMM YYYY"),
                         "completed": st.column_config.DatetimeColumn(format="DD MMM YYYY")})
