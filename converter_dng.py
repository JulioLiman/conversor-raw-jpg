"""
Conversão em lote DNG -> JPG usando rawpy (LibRaw) com o balanço de branco da câmera.

Uso:
    python converter_dng.py ORIGEM DESTINO [--limite N] [--processos N] [--qualidade 95]

- Percorre ORIGEM e subpastas, recria a mesma estrutura em DESTINO.
- Pula arquivos cujo JPG já existe no destino.
- Número de processos é calculado pela RAM livre (pode forçar com --processos).
- Erros vão para DESTINO\\erros_conversao.log.
"""
import argparse
import logging
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import psutil
import rawpy
from PIL import Image
from tqdm import tqdm

# Memória estimada que cada processo usa para revelar um DNG (~50 MB / 24-50 MP).
GB_POR_PROCESSO = 1.5
# Memória que sempre deixamos livre para o Windows e outros programas.
GB_RESERVA = 2.0


def calcular_processos() -> int:
    livre_gb = psutil.virtual_memory().available / 1024**3
    por_ram = int((livre_gb - GB_RESERVA) // GB_POR_PROCESSO)
    por_cpu = max(1, (os.cpu_count() or 2) - 1)  # deixa 1 núcleo livre
    return max(1, min(por_ram, por_cpu))


def converter(origem: str, destino: str, qualidade: int) -> str:
    """Converte um arquivo. Retorna o caminho do destino; lança exceção em caso de erro."""
    destino_p = Path(destino)
    destino_p.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino_p.with_name(destino_p.name + ".parcial")

    with rawpy.imread(origem) as raw:
        rgb = raw.postprocess(
            use_camera_wb=True,   # balanço de branco gravado pela câmera
            use_auto_wb=False,
            output_bps=8,
        )

    # Grava num arquivo temporário e renomeia no fim: assim um JPG cortado
    # (queda de energia, Ctrl+C) nunca é tratado como "já convertido".
    Image.fromarray(rgb).save(temporario, "JPEG", quality=qualidade, subsampling=0, optimize=True)
    os.replace(temporario, destino_p)

    # Mantém a data de modificação do original.
    st = os.stat(origem)
    os.utime(destino_p, (st.st_atime, st.st_mtime))
    return destino


def main() -> int:
    ap = argparse.ArgumentParser(description="Converte DNG em JPG mantendo a estrutura de pastas.")
    ap.add_argument("origem", type=Path)
    ap.add_argument("destino", type=Path)
    ap.add_argument("--qualidade", type=int, default=95)
    ap.add_argument("--processos", type=int, default=0, help="0 = automático pela RAM")
    ap.add_argument("--limite", type=int, default=0, help="converte só os N primeiros (teste)")
    args = ap.parse_args()

    origem = args.origem.resolve()
    destino = args.destino.resolve()
    if not origem.is_dir():
        print(f"Pasta de origem não encontrada: {origem}")
        return 1
    if destino == origem or origem in destino.parents:
        print("A pasta de destino não pode ficar dentro da pasta de origem.")
        return 1
    destino.mkdir(parents=True, exist_ok=True)

    log_path = destino / "erros_conversao.log"
    logging.basicConfig(
        filename=log_path, level=logging.INFO, encoding="utf-8",
        format="%(asctime)s %(levelname)s %(message)s",
    )

    todos = sorted(p for p in origem.rglob("*") if p.is_file() and p.suffix.lower() == ".dng")
    tarefas, pulados = [], 0
    for p in todos:
        alvo = destino / p.relative_to(origem).with_suffix(".jpg")
        if alvo.exists() and alvo.stat().st_size > 0:
            pulados += 1
            continue
        tarefas.append((str(p), str(alvo)))
    if args.limite:
        tarefas = tarefas[: args.limite]

    processos = args.processos or calcular_processos()
    print(f"DNGs encontrados: {len(todos)} | já convertidos (pulados): {pulados} | "
          f"a converter: {len(tarefas)} | processos em paralelo: {processos}")
    if not tarefas:
        return 0

    logging.info("Início: %d arquivos, %d processos, origem=%s destino=%s",
                 len(tarefas), processos, origem, destino)
    inicio = time.time()
    erros = 0
    with ProcessPoolExecutor(max_workers=processos) as pool:
        futuros = {pool.submit(converter, o, d, args.qualidade): o for o, d in tarefas}
        with tqdm(total=len(futuros), unit="foto", dynamic_ncols=True) as barra:
            for f in as_completed(futuros):
                o = futuros[f]
                try:
                    f.result()
                except Exception as e:  # noqa: BLE001 - registra e segue para o próximo
                    erros += 1
                    logging.error("%s -> %s: %s", o, type(e).__name__, e)
                    tqdm.write(f"ERRO: {o} ({type(e).__name__}: {e})")
                barra.set_postfix(erros=erros)
                barra.update(1)

    dur = time.time() - inicio
    ok = len(tarefas) - erros
    msg = f"Concluído: {ok} convertidos, {erros} erros, {pulados} pulados em {dur:.0f}s"
    logging.info(msg)
    print(msg)
    if erros:
        print(f"Veja os erros em: {log_path}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
