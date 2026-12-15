class ConnectorError(Exception):
    """Base class for connector failures."""


class ConnectorTransportError(ConnectorError):
    """Request failed because of a timeout or connection problem."""


class ConnectorHTTPError(ConnectorError):
    """Server returned an unsuccessful HTTP status."""


class ConnectorApplicationError(ConnectorError):
    """ServiceNow returned an application-level error message."""


class ConnectorResponseError(ConnectorError):
    """Response JSON or article schema was invalid."""