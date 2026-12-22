"""All indicators of the panel (TZ 4.7); the formulas in words are in docs/KORSATKICHLAR.md.

Rules every module here follows:

* A result that is not defined (nothing to divide by, an empty period, data that was never imported) is None
  and is shown as "—". A real zero stays 0.
* Shares are fractions from 0 to 1, times are seconds, days are Tashkent calendar days.
* Nothing is formatted or translated here: pages and reports receive plain numbers and codes.
"""
