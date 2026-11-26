# Lollipop

Lollipop is a desktop file archive management client for Discord. It uploads
files in 8 MiB parts, maintains a searchable local index, and reconstructs and
verifies files with SHA-256 when downloading.

## Requirements

- Python 3.10 or later
- PySide6 Qt Widgets native desktop interface (installed automatically; no web UI)
- A Discord bot added to a private server/channel
- Bot permissions: **View Channel**, **Read Message History**, **Send Messages**,
  **Attach Files**, and **Manage Messages** if remote deletion is needed

Discord is not a permanent file-storage service. Limits, quotas, and rate
limits may change. Splitting a file into parts works around the per-attachment
limit, but does not remove Discord's overall limits.

## Setup and launch

1. Create an application and bot in the
   [Discord Developer Portal](https://discord.com/developers/applications),
   invite the bot to your server, and grant the permissions listed above.
2. Copy the bot token and the target channel ID. Keep the token secret.
3. From the project directory, install and launch Lollipop:

   ```powershell
   python -m pip install -e .
   python -m lollipop
   ```

Alternatively, set `LOLLIPOP_DISCORD_TOKEN` and `LOLLIPOP_CHANNEL_ID` in the
environment. You can also enter them in the app's settings. On Windows, the
token is protected with DPAPI for the current Windows account; the channel ID
is stored in the local configuration. Persistent token storage on other
operating systems is not supported yet, so use environment variables there.

The SQLite index and settings are stored in `%LOCALAPPDATA%\Lollipop` on
Windows or `~/.local/share/Lollipop` on other systems. The index contains file
names, tags, hashes, Discord message IDs, and local paths to support resume; it
does not contain file contents or the token in plaintext. Environment
variables take precedence over saved credentials. The interface supports
Italian, English, Spanish, French, German, and Portuguese, and remembers
the selected language.

## Usage

- Use **Choose files** or **Choose folder**, then **Upload**. Folder selection
  includes files in subfolders.
- Optional tags are associated with uploaded files; search matches names and
  tags.
- Before each upload, choose encryption separately for every selected file.
  Encrypted files use streaming AES-256-GCM with a password-derived key
  (PBKDF2-HMAC-SHA256, 600,000 iterations). Saving the password with Windows
  DPAPI is an explicit opt-in; it is never placed in Discord markers. If you
  do not save it, Lollipop keeps it only for the current session, and an
  interrupted upload cannot be resumed after the app closes. Files synced from
  Discord ask for their password when downloaded, with an option to save it
  using DPAPI. Keep the password or the original Windows account/database:
  without either, encrypted files cannot be recovered. Discord markers still
  expose the file name, original size, and SHA-256 hash.
- Create nested archive folders, open them to browse their contents, and upload
  into the current folder. Right-click a folder or file to assign its color;
  drag a file or subfolder onto a destination folder to move it. Right-click a
  folder to rename it or remove it; removing a folder moves its files and
  subfolders to its parent, without deleting anything from Discord. This
  folder structure and its colors are local to Lollipop and do not change
  Discord filenames or channel structure.
- Right-click empty space in the archive and choose **Create folder**. While an
  upload is running, choose more files and press **Upload** to add another
  batch to the sequential queue; queued batches keep their selected tag and
  destination folder.
- Folder sizes include all files in that folder and its nested folders. Use
  the folder context menu's **Download folder…** command to export its full
  hierarchy; files must be complete, and an existing destination folder is
  never replaced.
- The archive table shows the Discord channel name after a successful sync.
- Bot settings show the total size of indexed Discord attachment parts. This
  is a local-index estimate; sync the archive to refresh it.
- **Sync archive** rebuilds the index from messages in the configured channel
  posted by the configured bot. Local entries not found during sync are kept
  and marked incomplete.
- **Resume** asks for the source file and uploads only missing parts after
  checking its size and SHA-256 hash. **Cancel upload** waits for any current
  Discord request to finish; uploaded parts remain available for resuming.
- **Upload history** records status, progress, speed, and errors.
- Select a file and choose **Download selected** to reconstruct and verify it.
- **Remove index** and **Clear index** only change the local database.
  **Delete from Discord** removes remote messages after confirmation.

Each part is stored as a separate Discord message. Keep the local database: it
maps archive entries to the Discord messages required for downloads.

---

# Lollipop (Italiano)

Lollipop è un client desktop per la gestione di archivi di file su Discord.
Carica i file in parti da 8 MiB, mantiene un indice locale ricercabile e
ricompone e verifica i file con SHA-256 durante il download.

## Requisiti

- Python 3.10 o successivo
- Interfaccia desktop nativa PySide6 Qt Widgets (installata automaticamente;
  non è una web UI)
- Un bot Discord aggiunto a un server/canale privato
- Permessi del bot: **View Channel**, **Read Message History**,
  **Send Messages**, **Attach Files** e **Manage Messages** per l'eliminazione
  remota

Discord non è un servizio di archiviazione permanente. Limiti, quote e rate
limit possono cambiare. Dividere un file in parti permette di superare il
limite del singolo allegato, ma non elimina i limiti complessivi di Discord.

## Preparazione e avvio

1. Crea un'app e un bot dal
   [Discord Developer Portal](https://discord.com/developers/applications),
   invita il bot nel server e assegna i permessi elencati sopra.
2. Copia il token del bot e l'ID del canale di destinazione. Mantieni segreto
   il token.
3. Dalla cartella del progetto, installa e avvia Lollipop:

   ```powershell
   python -m pip install -e .
   python -m lollipop
   ```

In alternativa, imposta `LOLLIPOP_DISCORD_TOKEN` e `LOLLIPOP_CHANNEL_ID`
nell'ambiente. Puoi anche inserirli nelle impostazioni dell'app. Su Windows,
il token è protetto con DPAPI per l'account Windows corrente; l'ID del canale
viene salvato nella configurazione locale. Il salvataggio persistente del
token sugli altri sistemi operativi non è ancora supportato: usa le variabili
d'ambiente.

L'indice SQLite e le impostazioni si trovano in
`%LOCALAPPDATA%\Lollipop` su Windows oppure `~/.local/share/Lollipop` sugli
altri sistemi. L'indice contiene nomi, tag, hash, ID dei messaggi Discord e
percorsi locali per agevolare la ripresa, ma non i contenuti dei file né il
token in chiaro. Le variabili d'ambiente hanno la precedenza sulle credenziali
salvate. L'interfaccia è disponibile in italiano, inglese, spagnolo, francese,
tedesco e portoghese e ricorda la lingua selezionata.

## Utilizzo

- Usa **Scegli file** o **Scegli cartella**, poi **Carica**. La selezione di una
  cartella include anche i file nelle sottocartelle.
- I tag facoltativi vengono associati ai file caricati; la ricerca trova nomi
  e tag.
- Prima di ogni upload puoi scegliere separatamente quali file cifrare.
  I file cifrati usano AES-256-GCM in streaming con una chiave derivata dalla
  password (PBKDF2-HMAC-SHA256, 600.000 iterazioni). Salvare la password con
  DPAPI di Windows è una scelta esplicita; non viene mai inserita nei marker
  Discord. Se non la salvi, Lollipop la conserva solo per la sessione corrente
  e un upload interrotto non può essere ripreso dopo la chiusura dell'app.
  Per i file importati tramite sincronizzazione, la password viene richiesta
  al download e puoi scegliere di salvarla con DPAPI. Conserva la password o
  l'account Windows/database originale: senza uno di questi, i file cifrati
  non sono recuperabili. I marker Discord mostrano comunque nome, dimensione
  originale e hash SHA-256.
- Crea cartelle annidate e aprille per sfogliare i contenuti; i nuovi upload
  vanno nella cartella corrente. Fai clic destro su una cartella o un file per
  assegnargli un colore; trascina un file o una sottocartella sulla cartella di
  destinazione per spostarlo. Dal menu contestuale puoi rinominare o eliminare
  una cartella; eliminandola, file e sottocartelle passano alla cartella
  superiore, senza cancellare nulla da Discord. Struttura e colori sono locali
  a Lollipop e non modificano i nomi dei file o la struttura del canale Discord.
- Fai clic destro sullo spazio vuoto dell'archivio e scegli **Crea cartella**.
  Durante un upload puoi scegliere altri file e premere **Carica** per
  aggiungere un altro batch alla coda sequenziale; tag e cartella di
  destinazione vengono conservati per ogni batch.
- La dimensione delle cartelle somma tutti i file contenuti, anche nelle
  sottocartelle. Fai clic destro su una cartella e scegli **Scarica cartella…**
  per esportarne tutta la struttura; i file devono essere completi e una
  destinazione già esistente non viene sostituita.
- La tabella mostra il nome del canale Discord dopo una sincronizzazione
  riuscita.
- Le impostazioni del bot mostrano la dimensione totale delle parti indicizzate
  su Discord. È una stima basata sull'indice locale: sincronizza l'archivio per
  aggiornarla.
- **Aggiorna archivio** ricostruisce l'indice leggendo i messaggi del canale
  pubblicati dal bot configurato. Gli elementi locali non trovati vengono
  mantenuti e contrassegnati come incompleti.
- **Riprendi** chiede il file sorgente e carica solo le parti mancanti dopo
  averne verificato dimensione e hash SHA-256. **Interrompi upload** attende
  la fine di un'eventuale richiesta Discord in corso; le parti caricate restano
  disponibili per la ripresa.
- **Cronologia upload** conserva stato, progresso, velocità ed errori.
- Seleziona un file e scegli **Scarica selezionato** per ricomporlo e
  verificarlo.
- **Rimuovi indice** e **Svuota indice** agiscono solo sul database locale.
  **Elimina da Discord** rimuove i messaggi remoti dopo una conferma.

Ogni parte è un messaggio Discord distinto. Conserva il database locale:
associa gli elementi dell'archivio ai messaggi Discord necessari per i download.
