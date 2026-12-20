class Problem(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


def require(row, kind):
    if not row:
        raise Problem(404, "not_found", f"Unknown {kind}")
    return row
