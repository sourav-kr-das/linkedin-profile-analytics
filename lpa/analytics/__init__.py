"""Pure statistics functions (DataFrame in -> DataFrame / dict out).

Rules every function follows (and the tests check):
* Accepts empty frames and frames with all-NA columns and returns an empty
  result instead of raising.
* Uses only canonical column names from ``lpa.schema``.
* Does not modify its inputs.
"""
