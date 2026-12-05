"""LinkedIn Profile Analytics - core package.

Everything in ``lpa`` is plain Python + pandas (no Streamlit). That keeps the
logic easy to unit-test and lets the user interface in ``ui`` stay thin.

Sub-modules
-----------
schema       Registry of every known LinkedIn export file and its columns.
readers      Robust CSV / XLSX reading (preambles, encodings, broken rows).
dates        Parses the ~20 different date formats LinkedIn uses.
conform      Maps raw columns onto the registry; never raises on missing data.
detection    Works out which dataset a file is (by name, then by content).
inspection   Builds and saves the file-structure inspection report.
library      Merges repeated / overlapping exports without duplicates.
security     Encrypted vault (AES-256-GCM + scrypt) and masking helpers.
store        Loads the vault into a DataStore with safe accessors.
config       config.json handling and keyword rules.
analytics    Pure statistics functions, one module per area.
"""

__version__ = "2.0.0"
