# Conversor de fotos RAW e HEIC para JPG em lote

Converte fotos RAW (DNG, Canon, Nikon, Sony, Fujifilm e outras) e fotos HEIC de celular para JPG, percorrendo uma pasta e todas as subpastas. A estrutura de pastas e os nomes dos arquivos são mantidos no destino.

As fotos RAW são reveladas com [rawpy](https://github.com/letmaik/rawpy) (LibRaw) usando o **balanço de branco gravado pela câmera**. Isso evita o tom esverdeado que alguns conversores produzem ao estimar o balanço de branco por conta própria.

## Formatos aceitos

| Tipo | Extensões |
|---|---|
| RAW | `.dng`, Canon (`.cr2`, `.cr3`, `.crw`), Nikon (`.nef`, `.nrw`), Sony (`.arw`, `.srf`, `.sr2`), Fujifilm (`.raf`), Olympus/OM (`.orf`), Panasonic/Leica (`.rw2`, `.raw`, `.rwl`), Pentax (`.pef`), Samsung (`.srw`), Hasselblad (`.3fr`, `.fff`), Phase One (`.iiq`), Sigma (`.x3f`), Epson/Kodak (`.erf`, `.kdc`, `.dcr`), Minolta (`.mrw`), Leaf (`.mos`) |
| HEIC | `.heic`, `.heif` |

As extensões são reconhecidas com letras maiúsculas ou minúsculas. Outros arquivos da pasta de origem (JPG, PNG, vídeos) são ignorados.

## Recursos

- Mantém a estrutura de subpastas e os nomes dos arquivos (`Pasta/Foto (1).CR3` → `Pasta/Foto (1).jpg`).
- JPG com qualidade 95 por padrão, resolução cheia e cor completa (4:4:4).
- HEIC: aplica a rotação da foto e copia os dados da câmera (EXIF) para o JPG.
- Nomes repetidos: se a mesma pasta tiver `Foto.DNG` e `Foto.HEIC`, o RAW gera `Foto.jpg` e o HEIC gera `Foto_heic.jpg`. Um nunca apaga o outro.
- Pula as fotos que já foram convertidas. Se a execução for interrompida, basta rodar o mesmo comando de novo para continuar.
- Nunca deixa um JPG incompleto: cada arquivo é gravado como `.parcial` e só recebe o nome final quando termina.
- Converte várias fotos ao mesmo tempo, com o número de processos calculado pela RAM livre, para não travar o computador.
- Mostra uma barra de progresso e registra os erros em `erros_conversao.log`, na pasta de destino.
- Mantém a data de modificação do arquivo original.

## Instalação

Requer Python 3.10 ou mais recente.

```bash
pip install -r requirements.txt
```

## Uso

```bash
python converter_fotos.py ORIGEM DESTINO
```

Exemplo no Windows:

```powershell
python converter_fotos.py "C:\Fotos\Originais" "C:\Fotos\JPG"
```

Para testar com poucas fotos antes de converter tudo:

```powershell
python converter_fotos.py "C:\Fotos\Originais" "C:\Fotos\JPG" --limite 3
```

### Opções

| Opção | Padrão | Descrição |
|---|---|---|
| `--qualidade N` | `95` | Qualidade do JPG (1–100). |
| `--processos N` | automático | Quantas fotos converter ao mesmo tempo. O automático reserva cerca de 1,5 GB de RAM por processo, deixa 2 GB livres e usa no máximo o número de núcleos menos um. |
| `--limite N` | todas | Converte só as N primeiras fotos que ainda faltam, útil para testes. |

## Observações

- Nas fotos RAW, os metadados EXIF (data da foto, câmera, lente) não são copiados para o JPG.
- O JPG não guarda a margem de edição do RAW. Mantenha os arquivos originais guardados.
