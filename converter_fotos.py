"""
Conversão em lote de fotos RAW (DNG, CR2, CR3, NEF, ARW, RAF...) e HEIC para JPG.

Uso:
    python converter_fotos.py ORIGEM DESTINO [--limite N] [--processos N] [--qualidade 95]

- Percorre ORIGEM e subpastas, recria a mesma estrutura em DESTINO.
- RAW é revelado com rawpy (LibRaw) usando o balanço de branco da câmera.
- HEIC/HEIF é convertido com pillow-heif, mantendo os dados da câmera (EXIF).
- Pula arquivos cujo JPG já existe no destino.
- Se dois arquivos da mesma pasta gerariam o mesmo JPG (ex.: Foto.DNG e Foto.HEIC),
  o RAW fica com o nome normal e o outro recebe o sufixo da extensão (Foto_heic.jpg).
- Número de processos é calculado pela RAM livre (pode forçar com --processos).
- Erros vão para DESTINO\\erros_conversao.log.
"""
import argparse
import logging
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import psutil
import rawpy
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from tqdm import tqdm

register_heif_opener()

# Formatos RAW lidos pelo LibRaw.
EXT_RAW = {
    ".dng",                    # Adobe / vários fabricantes e celulares
    ".cr2", ".cr3", ".crw",    # Canon
    ".nef", ".nrw",            # Nikon
    ".arw", ".srf", ".sr2",    # Sony
    ".raf",                    # Fujifilm
    ".orf",                    # Olympus / OM System
    ".rw2", ".raw",            # Panasonic / Leica
    ".pef",                    # Pentax
    ".srw",                    # Samsung
    ".3fr", ".fff",            # Hasselblad
    ".iiq",                    # Phase One
    ".rwl",                    # Leica
    ".x3f",                    # Sigma
    ".erf", ".kdc", ".dcr",    # Epson / Kodak
    ".mrw",                    # Minolta
    ".mos",                    # Leaf
}
EXT_HEIC = {".heic", ".heif"}
EXT_TODAS = EXT_RAW | EXT_HEIC

# Memória estimada que cada processo usa para revelar uma foto RAW de 24-50 MP.
GB_POR_PROCESSO = 1.5
# Memória que sempre deixamos livre para o Windows e outros programas.
GB_RESERVA = 2.0

ORIENTACAO_EXIF = 0x0112


def calcular_processos() -> int:
    livre_gb = psutil.virtual_memory().available / 1024**3
    por_ram = int((livre_gb - GB_RESERVA) // GB_POR_PROCESSO)
    por_cpu = max(1, (os.cpu_count() or 2) - 1)  # deixa 1 núcleo livre
    return max(1, min(por_ram, por_cpu))


def abrir_raw(origem: str) -> tuple[Image.Image, bytes | None]:
    with rawpy.imread(origem) as raw:
        rgb = raw.postprocess(
            use_camera_wb=True,   # balanço de branco gravado pela câmera
            use_auto_wb=False,
            output_bps=8,
        )
    # rawpy já aplica a rotação da câmera; o EXIF do RAW não é copiado.
    return Image.fromarray(rgb), None


def abrir_heic(origem: str) -> tuple[Image.Image, bytes | None]:
    with Image.open(origem) as im:
        im = ImageOps.exif_transpose(im)  # aplica a rotação nos pixels
        exif = im.getexif()
        exif[ORIENTACAO_EXIF] = 1         # e zera a tag, para não girar duas vezes
        return im.convert("RGB"), exif.tobytes()


def converter(origem: str, destino: str, qualidade: int) -> str:
    """Converte um arquivo. Retorna o caminho do destino; lança exceção em caso de erro."""
    destino_p = Path(destino)
    destino_p.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino_p.with_name(destino_p.name + ".parcial")

    if Path(origem).suffix.lower() in EXT_HEIC:
        imagem, exif = abrir_heic(origem)
    else:
        imagem, exif = abrir_raw(origem)

    extras = {"exif": exif} if exif else {}
    # Grava num arquivo temporário e renomeia no fim: assim um JPG cortado
    # (queda de energia, Ctrl+C) nunca é tratado como "já convertido".
    imagem.save(temporario, "JPEG", quality=qualidade, subsampling=0, optimize=True, **extras)
    os.replace(temporario, destino_p)

    # Mantém a data de modificação do original.
    st = os.stat(origem)
    os.utime(destino_p, (st.st_atime, st.st_mtime))
    return destino


def planejar(origem: Path, destino: Path) -> list[tuple[Path, Path]]:
    """Liga cada foto da origem ao JPG de destino, resolvendo nomes repetidos."""
    fotos = sorted(p for p in origem.rglob("*") if p.is_file() and p.suffix.lower() in EXT_TODAS)

    grupos: dict[Path, list[Path]] = defaultdict(list)
    for p in fotos:
        grupos[destino / p.relative_to(origem).with_suffix(".jpg")].append(p)

    plano = []
    for alvo, origens in grupos.items():
        # O RAW tem prioridade pelo nome normal; os demais ganham sufixo da extensão.
        origens.sort(key=lambda p: (p.suffix.lower() not in EXT_RAW, p.suffix.lower()))
        plano.append((origens[0], alvo))
        for p in origens[1:]:
            sufixo = p.suffix.lower().lstrip(".")
            plano.append((p, alvo.with_name(f"{alvo.stem}_{sufixo}.jpg")))
    return sorted(plano)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Converte fotos RAW e HEIC em JPG mantendo a estrutura de pastas.")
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

    plano = planejar(origem, destino)
    tarefas, pulados = [], 0
    for p, alvo in plano:
        if alvo.exists() and alvo.stat().st_size > 0:
            pulados += 1
            continue
        tarefas.append((str(p), str(alvo)))
    if args.limite:
        tarefas = tarefas[: args.limite]

    processos = args.processos or calcular_processos()
    print(f"Fotos encontradas: {len(plano)} | já convertidas (puladas): {pulados} | "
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
    msg = f"Concluído: {ok} convertidas, {erros} erros, {pulados} puladas em {dur:.0f}s"
    logging.info(msg)
    print(msg)
    if erros:
        print(f"Veja os erros em: {log_path}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
