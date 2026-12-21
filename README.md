# Formatador de Pendrives

Programa de terminal, **100% Python** (só biblioteca padrão), que formata pendrives
no **Linux**, no **Windows** e no **macOS** usando o comando nativo de cada sistema.

> ⚠️ **Formatação apaga tudo.** O programa mostra o plano completo, pede confirmação
> digitada e nunca toca no disco do sistema. Mesmo assim, confira o dispositivo
> escolhido antes de confirmar.

---

## Como o programa funciona

Ao iniciar, ele pergunta **qual sistema operacional** você está usando (Linux,
Windows ou macOS) e, com base na resposta, usa o formatador daquele sistema:

| Sistema | Ferramentas usadas | O que acontece |
|---|---|---|
| **Linux** | `lsblk`, `umount`, `wipefs`, `parted`, `mkfs.*`, `sync` | desmonta, apaga assinaturas, cria tabela MBR + partição e formata |
| **Windows** | PowerShell: `Clear-Disk`, `Initialize-Disk`, `New-Partition`, `Format-Volume` | limpa o disco, cria a partição e formata |
| **macOS** | `diskutil unmountDisk`, `diskutil eraseDisk` | desmonta e recria o volume de uma vez |

Depois disso o fluxo é sempre o mesmo:

1. **Lista os dispositivos** (modelo, tamanho, se é removível, o que tem dentro).
2. Você **escolhe o pendrive** pelo número.
3. Pergunta **se quer mudar o nome** (rótulo) do pendrive — responda `s` ou `n`.
   Se responder `n`, ele mantém o nome atual (ou usa `PENDRIVE` se não houver).
4. Pergunta **qual tipo de formatação** você quer, mostrando o **recomendado**.
5. Mostra o **plano completo** com todos os comandos que serão executados.
6. Pede para você **digitar o nome do dispositivo** para confirmar.
7. Executa **mostrando a saída de cada comando ao vivo** e confere o resultado.

## Formatos disponíveis

| Formato | Rótulo máx. | Limite por arquivo | Onde funciona |
|---|---|---|---|
| **exFAT** (recomendado) | 11 | praticamente ilimitado | Windows, macOS, Linux |
| FAT32 | 11 | 4 GB | em todo lugar, inclusive rádios/TVs antigos |
| NTFS | 32 | praticamente ilimitado | Windows e Linux (macOS: só leitura) |
| ext4 | 16 | praticamente ilimitado | só Linux |
| APFS | 27 | praticamente ilimitado | só macOS |

A recomendação é calculada na hora:

- pendrive de até ~4 GB → **FAT32** (o limite de 4 GB por arquivo não atrapalha);
- qualquer outro caso → **exFAT**, que é lido e gravado nos três sistemas.

## Como rodar

```bash
# 1) demonstração completa, sem tocar em nenhum dispositivo (recomendado para testar)
python main.py --demo

# 2) ver o programa no estilo de um sistema específico
python main.py --demo --platform windows
python main.py --demo --platform macos

# 3) listar os discos
python main.py --list

# 4) ver o plano e os comandos sem executar
python main.py --dry-run

# 5) formatar de verdade
python main.py
```

### Permissões

- **Linux:** rode com `sudo python3 main.py` (ou tenha `sudo` disponível).
  Para exFAT instale `exfatprogs`; para NTFS, `ntfs-3g`; para FAT32, `dosfstools`.
- **Windows:** abra o **PowerShell como Administrador**.
- **macOS:** o `diskutil` normalmente não exige `sudo` para discos externos.

## Segurança embutida

- **Nunca** formata o disco do sistema (`is_system`).
- Só lista e sugere discos **removíveis**; discos fixos exigem confirmação extra.
- O plano inteiro é montado e exibido **antes** de qualquer alteração.
- É preciso **digitar o nome do dispositivo** para liberar a execução.
- `--demo` e `--dry-run` permitem ver tudo funcionando sem risco nenhum.
- Se um passo falha, a execução para imediatamente.

## Estrutura do projeto

```
formatador-pendrive/
├── main.py                     # ponto de entrada (argumentos de linha de comando)
├── penformat/
│   ├── runner.py               # fluxo: perguntas → plano → confirmação → execução
│   ├── ui.py                   # cores, menus, tabelas e mensagens
│   ├── models.py               # Drive, Partition, Step, FormatPlan
│   ├── fs_types.py             # catálogo de formatos + recomendação
│   ├── labels.py               # regras de nome de cada formato
│   └── backends/
│       ├── base.py             # execução de passos com saída ao vivo
│       ├── linux.py            # parted + mkfs.*
│       ├── windows.py          # PowerShell + Format-Volume
│       ├── macos.py            # diskutil
│       └── demo.py             # simulação usada por --demo
├── requirements.txt            # nenhuma dependência externa
└── .vscode/launch.json         # configurações prontas para o VS Code
```

## Exemplo de sessão (modo demonstração)

```
  1. Sistema operacional
  Qual sistema você está usando?
    1) Linux
    2) Windows   (detectado)   ← padrão
    3) macOS
  Escolha de 1 a 3: 2

  2. Escolha o pendrive
   #  Dispositivo  Modelo                  Tamanho   Removível  Conteúdo atual
   1  Disco 3      SanDisk Cruzer Blade    16,0 GB   sim        E: · FAT32 · PENDRIVE
   2  Disco 0      Samsung SSD 980 PRO 1TB 1,0 TB    não        C: · NTFS · Windows  [SISTEMA]

  3. Nome do pendrive
  Nome atual: PENDRIVE
  Quer mudar o nome do pendrive? [s/N]: s
  Digite o novo nome do pendrive: TRABALHO

  4. Tipo de formatação
  Qual tipo você quer? (recomendado: exFAT)
    1) exFAT  — Windows, macOS e Linux · arquivos de qualquer tamanho   ← RECOMENDADO
    2) FAT32  — compatibilidade máxima · rádios, TVs e consoles antigos
    3) NTFS   — padrão do Windows · no macOS só leitura
```
