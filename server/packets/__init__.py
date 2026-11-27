"""The board packet: what a board is given for one closed month, saved as it
was made.

A staff member makes a packet with `make_board_packet`. It holds the month's
four statements, the reconciliation of each bank account, the payments made
to vendors, a summary worked out from those, and a note. The figures
themselves are saved, as one JSON value, so that a packet reads the same
next year whatever is adopted, reconciled again or renamed in between.
Making the same month again adds a version; nothing is replaced.

It posts nothing and changes nothing in the books.
"""
