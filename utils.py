from datetime import datetime 
from decimal import Decimal, InvalidOperation 
from typing import Any 

def dt(v: Any) -> datetime | None:
    if v is None or isinstance(v, datetime): 
        return v 
    if isinstance(v, (int, float)):
        try: 
            return datetime.fromtimestamp(float(v)) 
        except (OSError, OverflowError, ValueError): 
            return None 
    s = str(v).strip() 
    if not s: 
        return None 
    try: 
        return datetime.fromisoformat(s.replace("Z", "+00:00")) 
    except Exception: 
        pass 
    for fmt in ( "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", 
                 "%Y-%m-%dT%H:%M", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", 
                 "%d.%m.%Y", "%Y-%m-%d", 
    ): 
        try: 
            return datetime.strptime(s, fmt) 
        except Exception: 
            continue 
    return None
        
def dec(v: Any) -> Decimal | None: 
    """Строка/число -> Decimal. 'бесплатно'/'free'/'0' -> Decimal('0').""" 
    if v is None: 
        return None 
    if isinstance(v, Decimal): 
        return v 
    s = str(v).strip().replace(",", ".") 
    if not s or s.lower() in {"бесплатно", "free", "0", "0.0", "0,0"}: 
        return Decimal("0")
    try: 
        return Decimal(s) 
    except InvalidOperation: 
        return None 
    
def int_(v: Any) -> int | None: 
    try: 
        return int(str(v).strip()) 
    except Exception: 
        return None 
    
def lst(x: Any) -> list[str]: 
    if x is None: 
        return [] 
    if isinstance(x, list): 
        if x and isinstance(x[0], dict): 
            return [str(t.get("name", "")).strip() for t in x if str(t.get("name", "")).strip()] 
        return [str(i).strip() for i in x if str(i).strip()] 
    return [str(x).strip()] if str(x).strip() else [] 

def fk(d: dict[str, Any], *ks: str) -> Any: 
    """Первый существующий ключ из списка, иначе None.""" 
    return next((d[k] for k in ks if k in d), None) 

def flt(v: Any) -> float | None: 
    try: 
        return float(v) 
    except Exception: 
        return None