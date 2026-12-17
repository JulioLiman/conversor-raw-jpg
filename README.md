# Conversor DNG → JPG em lote

Converte fotos RAW em formato DNG para JPG, percorrendo uma pasta e todas as subpastas. A estrutura de pastas e os nomes dos arquivos são mantidos no destino.

As fotos são reveladas com [rawpy](https://github.com/letmaik/rawpy) (LibRaw) usando o **balanço de branco gravado pela câmera**. Isso evita o tom esverdeado que alguns conversores produzem ao estimar o balanço de branco por conta própria.

## Recursos

- Mantém a estrutura de subpastas e os nomes dos arquivos (`Pasta/Foto (1).DNG` → `Pasta/Foto (1).jpg`).
- JPG com qualidade 95 por padrão, resolução cheia e cor completa (4:4:4).
- Pula as fotos que já foram convertidas. Se a execução for interrompida, basta rodar o mesmo comando de novo para continuar.
- Nunca deixa um JPG incompleto: cada arquivo é gravado como `.parcial` e só recebe o nome final quando termina.
- Converte várias fotos ao mesmo tempo, com o número de processos calculado pela RAM livre, para não travar o computador.
- Mostra uma barra de progresso e registra os erros em `erros_conversao.log`, na pasta de destino.
- Mantém a data de modificação do arquivo original.

## Instalação

Requer Python 3.9 ou mais recente.

```bash
pip install -r requirements.txt
```

## Uso

```bash
python converter_dng.py ORIGEM DESTINO
```

Exemplo no Windows:

```powershell
python converter_dng.py "C:\Fotos\DNG" "C:\Fotos\JPG"
```

Para testar com poucas fotos antes de converter tudo:

```powershell
python converter_dng.py "C:\Fotos\DNG" "C:\Fotos\JPG" --limite 3
```

### Opções

| Opção | Padrão | Descrição |
|---|---|---|
| `--qualidade N` | `95` | Qualidade do JPG (1–100). |
| `--processos N` | automático | Quantas fotos converter ao mesmo tempo. O automático reserva cerca de 1,5 GB de RAM por processo, deixa 2 GB livres e usa no máximo o número de núcleos menos um. |
| `--limite N` | todas | Converte só as N primeiras fotos que ainda faltam, útil para testes. |

O script só converte arquivos `.dng`. Outros arquivos da pasta de origem (JPG, HEIC, PNG) são ignorados.

## Observações

- Os metadados EXIF (data da foto, câmera, lente) não são copiados para o JPG.
- O JPG não guarda a margem de edição do RAW. Mantenha os DNG originais guardados.
