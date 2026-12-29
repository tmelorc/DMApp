import json
from pathlib import Path
import urllib.request

URLS_PADRAO = {
    "distro": "https://raw.githubusercontent.com/tmelorc/DMApp/refs/heads/main/data_exemplo/distro-teste.json",
    "grade": "https://raw.githubusercontent.com/tmelorc/DMApp/refs/heads/main/data_exemplo/grade-teste.json",
    "docentes": "https://raw.githubusercontent.com/tmelorc/DMApp/refs/heads/main/data_exemplo/docentes.json"
}


def baixar_json_servidor(
    url: str,
    destino: Path,
    tipo_esperado: str,
    timeout: int = 15,
) -> Path:
    """Baixa um JSON do servidor, valida o formato/tipo e salva em destino."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "DMApp/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        conteudo = resp.read().decode("utf-8")

    # Valida se é um JSON válido antes de sobrescrever o arquivo local
    dados = json.loads(conteudo)
    tipo_arquivo = dados.get("meta", {}).get("tipo")
    # print(f"url: {url}\ntipo: {tipo_arquivo}\ntipo esperado: {tipo_esperado}")
    if tipo_arquivo != tipo_esperado:
        raise ValueError(
            f"O arquivo baixado tem tipo '{tipo_arquivo}', "
            f"mas o esperado era '{tipo_esperado}'."
        )

    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(dados, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return destino


def baixar_arquivos_padrao(data_dir: Path) -> tuple[Path, Path, Path]:
    """Baixa grade-teste.json, distro-teste.json e docentes.json originais para a pasta data."""
    grade_dest = baixar_json_servidor(
        URLS_PADRAO["grade"],
        data_dir / "grade-teste.json",
        tipo_esperado="grade",
    )
    distro_dest = baixar_json_servidor(
        URLS_PADRAO["distro"],
        data_dir / "distro-teste.json",
        tipo_esperado="distro",
    )
    docentes_dest = baixar_json_servidor(
        URLS_PADRAO["docentes"],
        data_dir / "docentes-teste.json",
        tipo_esperado="docentes",
    )
    return grade_dest, distro_dest, docentes_dest
