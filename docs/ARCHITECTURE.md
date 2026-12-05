# Architecture

## Layers
| Layer | Folder | Responsibility |
|---|---|---|
| Core | `lpa/` | Plain Python + pandas: reading, schema, conforming, merging, inspection, encryption, statistics. No Streamlit. Fully unit-tested. |
| UI | `ui/` | Streamlit: sidebar, passphrase screens, one module per page. Pages call `lpa.analytics` and draw results. |
| Entry | `app.py` | Wires it together for each run. |

## Data flow
```mermaid
flowchart LR
    U[Upload / data/inbox] -->|AES-256-GCM| V[(Encrypted vault<br/>data/vault)]
    V -->|decrypt in memory| X[Expand zips<br/>detection.py]
    X --> D{Which dataset?<br/>name → content}
    D -->|known| R[Read<br/>readers.py]
    D -->|unknown| E[Data explorer]
    R --> C[Conform to schema<br/>conform.py]
    C --> M[Merge exports<br/>library.py]
    M --> S[DataStore<br/>store.py]
    C --> I[Inspection report<br/>inspection.py]
    I --> RP[(data/reports)]
    S --> A[Statistics<br/>lpa/analytics]
    A --> P[Pages<br/>ui/pages]
```

## One run (Streamlit re-runs `app.py` on every interaction)
```mermaid
sequenceDiagram
    participant B as Browser
    participant App as app.py
    participant Auth as ui/auth.py
    participant Store as ui/data.py
    participant Page as ui/pages/<page>.py
    B->>App: click / upload
    App->>Auth: key in session? not timed out?
    Auth-->>B: passphrase screen (stop) if locked
    App->>Store: load_store (cached per vault state, per session)
    Store->>Store: decrypt → detect → read → conform → merge → inspect
    App->>Page: render(ctx) inside safe_section
    Page-->>B: KPIs, charts, tables
```

## The resilience contract
1. **Schema registry** (`lpa/schema.py`) declares every known file and its canonical columns.
2. **Conform** maps raw headers → canonical names (exact → alias → camelCase → unique prefix) and
   **always adds every canonical column** (empty when missing).
3. **`DataStore.get(key)`** always returns a complete, typed frame — empty if the file is gone.
4. **Analytics functions** accept empty input and return empty results (tested for every function).
5. **`safe_section`** wraps every page and section: an unexpected error shows a short note and is
   logged to `data/reports/app_errors.log`; the rest of the app keeps working.
6. **Inspection report** records every deviation so you can see *what* LinkedIn changed.

## Adding a new LinkedIn file
1. Add a `Dataset(...)` entry in `lpa/schema.py` (columns, required, sensitive, merge rule).
2. Write a statistics function in `lpa/analytics/` and a test in `tests/test_analytics.py`
   (including an empty-input call in `EMPTY_CALLS`).
3. Show it in a page in `ui/pages/`.

## Adding a page
Create `ui/pages/my_page.py` with `render(ctx)`, add it to `PAGES` in `ui/sidebar.py` and to
`PAGE_RENDERERS` in `app.py`.
