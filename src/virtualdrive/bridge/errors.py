"""Erros públicos do contrato HTTP v1."""

from fastapi.responses import JSONResponse


ERRORS = {
    "invalid_json": (400, "JSON malformado."),
    "unauthorized": (401, "Token ausente ou inválido."),
    "address_not_allowed": (403, "Intervalo de endereços fora do escopo permitido."),
    "not_found": (404, "Rota inexistente."),
    "method_not_allowed": (405, "Método não permitido."),
    "body_too_large": (413, "Corpo acima do limite permitido."),
    "unsupported_media_type": (415, "Envie o corpo como application/json."),
    "invalid_request": (422, "Campos, tipos ou faixas inválidos."),
    "modbus_exception": (422, "Operação rejeitada pelo inversor."),
    "rate_limited": (429, "Limite de requisições atingido."),
    "busy": (429, "Capacidade de processamento atingida."),
    "invalid_modbus_response": (502, "Resposta Modbus inesperada ou identificação incompatível."),
    "modbus_unavailable": (503, "Destino Modbus indisponível."),
    "modbus_timeout": (504, "Destino Modbus sem resposta no prazo."),
    "internal_error": (500, "Falha interna do Bridge."),
}


class BridgeError(Exception):
    def __init__(self, code, *, modbus_exception=None, write_unknown=False):
        super().__init__(code)
        self.code = code
        self.modbus_exception = modbus_exception
        self.write_unknown = write_unknown

    def response(self, headers=None):
        status, message = ERRORS[self.code]
        headers = {**(headers or {}), "Cache-Control": "no-store"}
        error = {"code": self.code, "message": message}
        if self.modbus_exception is not None:
            error["modbus_exception"] = self.modbus_exception
        if self.write_unknown:
            error["write_outcome"] = "unknown"
        if status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        if status == 429:
            headers["Retry-After"] = "1"
        return JSONResponse({"ok": False, "error": error}, status, headers=headers)
