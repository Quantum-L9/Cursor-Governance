"""The loan store in memory. The suite supplies it, as a consumer supplies its own."""

PORT = "urn:disposable:lending:port:LoanStore:1.0"


class Store:
    def __init__(self, used=0, limit=2, lost=False):
        self.used, self.limit, self.lost = used, limit, lost
        self.notices = {}

    def read_member(self, *, loan, member):
        before = {"stored": self.notices[loan]} if loan in self.notices else {}
        return "found", {"used": self.used, "limit": self.limit, **before}

    def read_loan(self, *, loan):
        return "answered", {"stored": self.notices[loan]} if loan in self.notices else {}

    def commit_loan(self, *, loan, expected_used, writes):
        if loan in self.notices:
            return "known", {"stored": self.notices[loan]}
        if expected_used != self.used:
            return "moved", {}
        records = dict(writes)
        self.used = records["member"]["used"]
        self.notices[loan] = records["notice"]
        return ("undecided" if self.lost else "committed"), {}
