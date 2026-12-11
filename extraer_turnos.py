"""
Extrae los turnos de Adoración Nocturna de un export de WhatsApp.

Paso 1: Genera un fichero de texto limpio con los turnos de cada reunión (para verificación).
Paso 2: Genera un JSON estructurado con fecha, turnos y personas.

Uso:
  python extraer_turnos.py <fichero_chat.txt>

Si no se pasa argumento, busca 'chat_adoracion.txt' en el mismo directorio.
"""

import re
import json
import sys
from pathlib import Path
from datetime import datetime


# ---------------------------------------------------------------------------
# Paso 0 – Leer todo el fichero y reconstruir mensajes multilínea
# ---------------------------------------------------------------------------
# Formato WhatsApp (español):  "13/2/26, 1:14 - Nombre: texto"
MSG_RE = re.compile(
    r"^(\d{1,2}/\d{1,2}/\d{2,4}),\s+(\d{1,2}:\d{2})\s+-\s+(.+?):\s(.*)",
    re.DOTALL,
)


def parse_messages(lines):
    """Devuelve lista de dicts {date_str, time_str, sender, text}."""
    messages = []
    current = None
    for line in lines:
        m = MSG_RE.match(line)
        if m:
            if current is not None:
                messages.append(current)
            current = {
                "date_str": m.group(1).strip(),
                "time_str": m.group(2).strip(),
                "sender": m.group(3).strip(),
                "text": m.group(4).strip(),
            }
        else:
            # Continuación del mensaje anterior
            if current is not None:
                current["text"] += "\n" + line.rstrip()
    if current is not None:
        messages.append(current)
    return messages


# ---------------------------------------------------------------------------
# Paso 1 – Detectar mensajes con turnos
# ---------------------------------------------------------------------------
# Patrones que identifican un mensaje de turnos:
#   - Contiene "Turnos" o "ADORACION NOCTURNA" o "Asistencia y distribuc"
#   - Y contiene al menos un rango horario (ej. "00:00 a 01:00" o "23.15-00.15")

HEADER_RE = re.compile(
    r"(turnos|adoraci[oó]n\s+nocturna|asistencia\s+y\s+distribuc)",
    re.IGNORECASE,
)

# Rangos horarios en distintos formatos
HOUR_RANGE_RE = re.compile(
    r"(\d{1,2}[:.]\d{2})\s*[-–a]\s*(\d{1,2}[:.]\d{2})"
)


def is_turno_message(msg):
    """Heurística para saber si un mensaje contiene la asignación de turnos."""
    text = msg["text"]
    has_header = bool(HEADER_RE.search(text))
    hour_matches = HOUR_RANGE_RE.findall(text)
    return has_header and len(hour_matches) >= 2


# ---------------------------------------------------------------------------
# Paso 2 – Extraer fecha de la adoración y los turnos
# ---------------------------------------------------------------------------
# La fecha puede venir explícita ("ADORACION NOCTURNA 12/02/2026") o se toma
# la fecha del propio mensaje de WhatsApp.

FECHA_EXPLICITA_RE = re.compile(
    r"ADORACI[OÓ]N\s+NOCTURNA\s+(\d{1,2}/\d{1,2}/\d{2,4})",
    re.IGNORECASE,
)

# Cada línea de turno tiene: algo como  "1. 00:00 a 01:00: Persona1 y Persona2"
# o "23.15-00.15: Persona1 y Persona2"
TURNO_LINE_RE = re.compile(
    r"""
    (?:^|\n)\s*                             # inicio de línea
    (?:\d[\.\)\-⁠]\s*)?                      # número opcional: "1." "2)" etc.
    (?:⁠)?                                  # carácter invisible a veces presente
    (\d{1,2}[:.]\d{2})                      # hora inicio
    \s*[-–a]\s*                             # separador
    (\d{1,2}[:.]\d{2})                      # hora fin
    \s*[:=]?\s+                             # separador antes de nombres (: = o solo espacio)
    (.+)                                    # nombres
    """,
    re.VERBOSE,
)


def parse_date(date_str):
    """Intenta parsear la fecha en varios formatos."""
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    return None


def split_personas(names_raw):
    """Divide un string de nombres en una lista de personas."""
    # Eliminar texto entre paréntesis tipo "(no seguro)" y notas de habitación
    names_raw = re.sub(r"\(.*?\)", "", names_raw)
    names_raw = re.sub(r"hab\s*\d+", "", names_raw, flags=re.IGNORECASE)
    # Separar por: "y", ",", "&"  — cuidando "y" dentro de nombres como "Zayas"
    # Estrategia: primero split por coma, luego por " y " 
    parts = []
    for chunk in re.split(r"\s*,\s*", names_raw):
        subparts = re.split(r"\s+y\s+", chunk)
        parts.extend(subparts)
    # Limpiar
    cleaned = []
    for p in parts:
        p = p.strip().strip("*_").strip()
        # Eliminar emojis y caracteres especiales
        p = re.sub(r"[⁠\u200b\u200c\u200d\ufeff]", "", p)
        p = p.strip()
        if p and len(p) > 1 and not p.startswith("hab"):
            cleaned.append(p)
    return cleaned


def extract_turnos(msg):
    """Extrae la info estructurada de un mensaje de turnos."""
    text = msg["text"]

    # Fecha de la adoración
    m_fecha = FECHA_EXPLICITA_RE.search(text)
    if m_fecha:
        fecha_adoracion = parse_date(m_fecha.group(1))
    else:
        fecha_adoracion = parse_date(msg["date_str"])
        # Si el mensaje se envió entre medianoche y las 7am, la adoración
        # es del día anterior (las vigilias empiezan el jueves por la noche).
        if fecha_adoracion:
            h, _m = (int(x) for x in msg["time_str"].split(":"))
            if 0 <= h < 7:
                from datetime import timedelta
                fecha_adoracion -= timedelta(days=1)

    fecha_str = fecha_adoracion.strftime("%Y-%m-%d") if fecha_adoracion else msg["date_str"]

    # Extraer cada turno
    turnos = []
    for m in TURNO_LINE_RE.finditer(text):
        hora_inicio = m.group(1).replace(".", ":")
        hora_fin = m.group(2).replace(".", ":")
        personas_raw = m.group(3)
        personas = split_personas(personas_raw)
        if personas:
            turnos.append({
                "hora_inicio": hora_inicio,
                "hora_fin": hora_fin,
                "personas": personas,
            })

    return {
        "fecha": fecha_str,
        "fecha_mensaje": msg["date_str"],
        "turnos": turnos,
        "todas_personas": sorted(
            set(p for t in turnos for p in t["personas"])
        ),
    }


# ---------------------------------------------------------------------------
# Paso 3 – Deduplicar: si hay dos mensajes de turnos con la misma fecha
#           nos quedamos con el último (suele ser corrección)
# ---------------------------------------------------------------------------
def dedup_reuniones(reuniones):
    by_fecha = {}
    for r in reuniones:
        by_fecha[r["fecha"]] = r  # el último gana
    return sorted(by_fecha.values(), key=lambda x: x["fecha"])


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        path = Path(__file__).parent / "chat_adoracion.txt"

    if not path.exists():
        print(f"Error: no se encuentra '{path}'")
        sys.exit(1)

    # Leer con encodings habituales de WhatsApp
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = path.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        print("No se pudo leer el fichero con ningún encoding conocido.")
        sys.exit(1)

    lines = text.splitlines()
    print(f"Líneas leídas: {len(lines)}")

    messages = parse_messages(lines)
    print(f"Mensajes parseados: {len(messages)}")

    # Filtrar mensajes de turnos
    turno_msgs = [m for m in messages if is_turno_message(m)]
    print(f"Mensajes con turnos detectados: {len(turno_msgs)}")

    # Extraer estructura
    reuniones = [extract_turnos(m) for m in turno_msgs]
    reuniones = [r for r in reuniones if r["turnos"]]  # sin turnos vacíos
    reuniones = dedup_reuniones(reuniones)
    print(f"Reuniones únicas con turnos: {len(reuniones)}")

    # --- Fichero de texto plano para verificación ---
    out_txt = path.with_name("turnos_verificacion.txt")
    with open(out_txt, "w", encoding="utf-8") as f:
        for r in reuniones:
            f.write(f"{'='*60}\n")
            f.write(f"FECHA ADORACIÓN: {r['fecha']}\n")
            f.write(f"Asistentes ({len(r['todas_personas'])}): {', '.join(r['todas_personas'])}\n")
            f.write(f"Turnos:\n")
            for t in r["turnos"]:
                personas_str = ", ".join(t["personas"])
                f.write(f"  {t['hora_inicio']} - {t['hora_fin']}: {personas_str}\n")
            f.write("\n")
    print(f"\nFichero de verificación: {out_txt}")

    # --- JSON ---
    out_json = path.with_name("turnos_adoracion.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(reuniones, f, ensure_ascii=False, indent=2)
    print(f"Fichero JSON:            {out_json}")


if __name__ == "__main__":
    main()
