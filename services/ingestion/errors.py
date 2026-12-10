class PermanentIngestionError(Exception):
    """Base class for document failures that should not be retried."""


class EncryptedPdfError(PermanentIngestionError):
    pass


class EmptyPdfError(PermanentIngestionError):
    pass


class CorruptPdfError(PermanentIngestionError):
    pass


class ScannedNoTextError(PermanentIngestionError):
    pass
