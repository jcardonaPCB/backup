"""
Sistema centralizado de logging
"""
import logging
import json
from datetime import datetime
from typing import Any, Dict


class JsonFormatter(logging.Formatter):
    """Formatea logs en JSON para mejor análisis en Cloud Logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # Incluir excepciones si existen
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)
        
        # Incluir campos extra
        if hasattr(record, 'extra_data'):
            log_data.update(record.extra_data)
        
        return json.dumps(log_data)


def get_logger(name: str) -> logging.Logger:
    """
    Obtiene un logger configurado
    
    Args:
        name: Nombre del logger (típicamente __name__)
        
    Returns:
        Logger configurado
    """
    logger = logging.getLogger(name)
    
    # Solo agregar handler si no existe
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = JsonFormatter()
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    
    return logger


def log_with_context(logger: logging.Logger, level: str, message: str, **context):
    """
    Log con contexto adicional
    
    Args:
        logger: Logger a usar
        level: Nivel de log (INFO, ERROR, WARNING, DEBUG)
        message: Mensaje
        **context: Datos adicionales
    """
    record = logging.LogRecord(
        name=logger.name,
        level=getattr(logging, level.upper()),
        pathname='',
        lineno=0,
        msg=message,
        args=(),
        exc_info=None
    )
    record.extra_data = context
    logger.handle(record)