from typing import Any


SUPPORTED_LANGUAGES = ("it", "en", "es", "fr", "de", "pt")
LANGUAGE_NAMES = {
    "it": "Italiano",
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "pt": "Português",
}


ENGLISH = {
    "Archivio Discord — Lollipop": "Lollipop — Discord File Archive",
    "Gestione archivio Discord": "Discord File Archive Management",
    "Impostazioni bot": "Bot settings",
    "Lingua": "Language",
    "Nuovo upload": "New upload",
    "Cerca:": "Search:",
    "Lettera:": "Starts with:",
    "Tutte": "All",
    "Cerca": "Search",
    "Mostra tutti": "Show all",
    "Carica file o cartella": "Upload files or folders",
    "Scegli file": "Choose files",
    "SCEGLI CARTELLA": "CHOOSE FOLDER",
    "Tag:": "Tag:",
    "Destinazione:": "Destination:",
    "Carica": "Upload",
    "Continua": "Continue",
    "Cifratura per file": "Per-file encryption",
    "Seleziona quali file cifrare prima dell'upload:": (
        "Choose which files to encrypt before uploading:"
    ),
    "File cifrato": "Encrypted file",
    "Password di cifratura": "Encryption password",
    "Inserisci una password di almeno 12 caratteri. "
    "Sarà usata per tutti i file selezionati.": (
        "Enter a password of at least 12 characters. "
        "It will be used for all selected files."
    ),
    "Password non valida": "Invalid password",
    "La password deve contenere almeno 12 caratteri.": (
        "The password must contain at least 12 characters."
    ),
    "Conferma password": "Confirm password",
    "Inserisci nuovamente la password di cifratura.": (
        "Enter the encryption password again."
    ),
    "Le password non coincidono.": "The passwords do not match.",
    "Cifratura non disponibile": "Encryption unavailable",
    "Password non disponibile": "Password unavailable",
    "Ripresa non disponibile": "Resume unavailable",
    "La password protetta non è presente nell'indice locale. "
    "Per evitare di mescolare parti cifrate con password diverse, "
    "non è possibile riprendere questo upload.": (
        "The protected password is not present in the local index. "
        "To avoid mixing encrypted parts made with different passwords, "
        "this upload cannot be resumed."
    ),
    "Password di cifratura non disponibile.": "Encryption password unavailable.",
    "Password errata o file cifrato danneggiato.": (
        "The password is incorrect or the encrypted file is damaged."
    ),
    "Il sale di cifratura non è valido.": "The encryption salt is invalid.",
    "Il nonce di cifratura non è valido.": "The encryption nonce is invalid.",
    "Inserisci la password usata per cifrare questo file.": (
        "Enter the password used to encrypt this file."
    ),
    "Salvare la password?": "Save password?",
    "Proteggere la password con DPAPI per questo account Windows?": (
        "Protect the password with DPAPI for this Windows account?"
    ),
    "Conservare la password protetta con DPAPI per riprendere "
    "gli upload e scaricare i file su questo account Windows?": (
        "Store the password protected with DPAPI to resume uploads and "
        "download files on this Windows account?"
    ),
    "La password non può essere vuota.": "The password cannot be empty.",
    "La password non è salvata nell'indice locale né disponibile in questa sessione.": (
        "The password is not saved in the local index or available in this session."
    ),
    "La password salvata non è leggibile; inseriscila manualmente. Dettagli: {error}": (
        "The saved password cannot be read; enter it manually. Details: {error}"
    ),
    "Salvare i segreti in modo protetto è supportato solo su Windows.": (
        "Protected secret storage is only supported on Windows."
    ),
    "Leggere i segreti protetti è supportato solo su Windows.": (
        "Reading protected secrets is only supported on Windows."
    ),
    "Il file è cambiato durante la preparazione della cifratura.": (
        "The file changed while encryption was being prepared."
    ),
    "La dimensione cifrata del file non corrisponde all'upload originale.": (
        "The encrypted size does not match the original upload."
    ),
    "File temporaneo cifrato non disponibile.": (
        "The temporary encrypted file is unavailable."
    ),
    "Metadati di cifratura non validi.": "Invalid encryption metadata.",
    "Interrompi upload": "Cancel upload",
    "Archivio": "Archive",
    "Cronologia upload": "Upload history",
    "Gruppo": "Group",
    "Canale": "Channel",
    "Cartella": "Folder",
    "Cartella:": "Folder:",
    "Tipo": "Type",
    "Su": "Up",
    "Nuova cartella": "New folder",
    "Crea cartella": "Create folder",
    "Nuova sottocartella": "New subfolder",
    "Apri cartella": "Open folder",
    "Scarica cartella…": "Download folder…",
    "Rinomina cartella…": "Rename folder…",
    "Elimina cartella…": "Delete folder…",
    "Nome della nuova cartella:": "New folder name:",
    "Rinomina cartella": "Rename folder",
    "Nuovo nome cartella:": "New folder name:",
    "Elimina cartella": "Delete folder",
    "Eliminare la cartella '{name}'? I file saranno spostati nella "
    "cartella superiore e le sottocartelle manterranno la loro "
    "struttura. Gli allegati Discord non saranno eliminati.": (
        "Delete folder '{name}'? Files will be moved to the parent folder, "
        "and subfolders will keep their structure. Discord attachments will "
        "not be deleted."
    ),
    "Cartella rinominata.": "Folder renamed.",
    "Cartella eliminata; contenuti spostati nella cartella superiore.": (
        "Folder deleted; contents moved to the parent folder."
    ),
    "Cartella spostata nella cartella di destinazione.": (
        "Folder moved to the destination folder."
    ),
    "File spostato nella cartella.": "File moved into the folder.",
    "Spostamento non riuscito": "Move failed",
    "Eliminazione cartella non riuscita": "Folder deletion failed",
    "Cartella creata.": "Folder created.",
    "Cartella principale non esiste.": "The parent folder does not exist.",
    "ID": "ID",
    "Nome file": "File name",
    "Percorso": "Path",
    "Dimensione": "Size",
    "Estensione": "Extension",
    "Tag": "Tag",
    "Messaggio": "Message",
    "Trasferito": "Transferred",
    "Stato": "Status",
    "Avviato": "Started",
    "Velocità": "Speed",
    "Dettagli / errore": "Details / error",
    "File": "File",
    "Trascina file o sottocartelle su una cartella per spostarli.": (
        "Drag files or subfolders onto a folder to move them."
    ),
    "Avanzamento": "Progress",
    "File corrente: —": "Current file: —",
    "Batch: —": "Batch: —",
    "Velocità: —": "Speed: —",
    "ETA: —": "ETA: —",
    "Aggiorna archivio": "Sync archive",
    "Scarica selezionato": "Download selected",
    "Riprendi": "Resume",
    "Elimina cronologia": "Delete history entry",
    "Svuota cronologia": "Clear history",
    "Scegli file…": "Choose files…",
    "Scegli cartella…": "Choose folder…",
    "Esci": "Exit",
    "Sincronizza archivio": "Sync archive",
    "Riprendi upload": "Resume upload",
    "Rinomina nell'archivio…": "Rename in archive…",
    "Colore cartella…": "Folder color…",
    "Elimina da Discord…": "Delete from Discord…",
    "?": "?",
    "Informazioni su Lollipop": "About Lollipop",
    "Gestione archivio file Discord\nUpload a parti, sincronizzazione e verifica SHA-256.": (
        "Discord File Archive Manager\nChunked uploads, synchronization, and SHA-256 verification."
    ),
    "Riprendi upload incompleto": "Resume incomplete upload",
    "Rimuovi solo dall'indice": "Remove from index only",
    "Elimina file da Discord…": "Delete file from Discord…",
    "Token del bot": "Bot token",
    "ID del canale": "Channel ID",
    "Impostazioni bot Discord": "Discord bot settings",
    "Impostazioni lingua": "Language preferences",
    "Impostazioni non salvate": "Settings not saved",
    "Impostazioni Discord salvate per questo account Windows.": (
        "Discord settings saved for this Windows account."
    ),
    "Il token sarà cifrato per il tuo account Windows.": (
        "The token will be encrypted for your Windows account."
    ),
    "Annulla": "Cancel",
    "Salva impostazioni": "Save settings",
    "Rinomina nell'archivio": "Rename in archive",
    "Nuovo nome file:": "New file name:",
    "Nome non valido": "Invalid name",
    "Inserisci un nome file valido senza percorso o caratteri riservati.": (
        "Enter a valid file name without a path or reserved characters."
    ),
    "Nome aggiornato nell'indice locale.": "Archive display name updated.",
    "Cartella non valida": "Invalid folder",
    "Usa un nome di massimo 80 caratteri senza separatori di percorso.": (
        "Use a folder name of at most 80 characters without path separators."
    ),
    "Il percorso della cartella non è valido.": "The folder path is invalid.",
    "Colore cartella": "Folder color",
    "Colore file…": "File color…",
    "Colore file": "File color",
    "Colore del file aggiornato.": "File color updated.",
    "Il colore del file non è valido.": "The file color is invalid.",
    "Il file selezionato non esiste.": "The selected file does not exist.",
    "Seleziona una cartella.": "Select a folder.",
    "Seleziona un file.": "Select a file.",
    "Assegna prima il file a una cartella.": "Assign the file to a folder first.",
    "Colore non valido": "Invalid color",
    "Colore della cartella aggiornato.": "Folder color updated.",
    "Il nome della cartella non è valido.": "The folder name is invalid.",
    "Impossibile creare la cartella.": "Could not create the folder.",
    "La cartella selezionata non esiste.": "The selected folder does not exist.",
    "La cartella di destinazione contiene già una cartella con lo stesso nome.": (
        "The destination already contains a folder with the same name."
    ),
    "Non puoi spostare una cartella al suo interno.": (
        "A folder cannot be moved inside itself."
    ),
    "Il colore della cartella non è valido.": "The folder color is invalid.",
    "Canale Discord: {name}": "Discord channel: {name}",
    "Non sincronizzato": "Not synced",
    "Aggiorna nome canale": "Refresh channel name",
    "Recupero nome canale…": "Looking up channel name…",
    "Nome canale aggiornato.": "Channel name updated.",
    "Nome canale non disponibile": "Channel name unavailable",
    "Totale caricato su Discord (indice locale): {size}": (
        "Total uploaded to Discord (local index): {size}"
    ),
    "La stima si basa sulle parti presenti nell'indice locale.": (
        "Estimate based on the parts recorded in the local index."
    ),
    "Nome canale non disponibile: {error}": "Channel name unavailable: {error}",
    "Il nome del canale non può essere vuoto.": "The channel name cannot be empty.",
    "Discord ha restituito informazioni sul canale non valide.": (
        "Discord returned invalid channel information."
    ),
    "Discord non ha restituito il nome del canale.": (
        "Discord did not return a channel name."
    ),
    "Scegli file da caricare": "Choose files to upload",
    "Scegli una cartella": "Choose a folder",
    "La cartella non contiene file.": "The folder contains no files.",
    "File non disponibili": "Files unavailable",
    "Scegli prima i file o una cartella da caricare.": (
        "Choose files or a folder before starting the upload."
    ),
    "Impostazioni non valide": "Invalid settings",
    "Il tag non può superare 128 caratteri.": "Tags cannot exceed 128 characters.",
    "Inserisci il token del bot Discord.": "Enter the Discord bot token.",
    "Il token del bot non può essere vuoto.": "The bot token cannot be empty.",
    "L'ID del canale Discord deve contenere solo cifre.": (
        "The Discord channel ID must contain digits only."
    ),
    "Salvare il token in modo protetto è supportato solo su Windows.": (
        "Protected token storage is only supported on Windows."
    ),
    "Leggere il token protetto è supportato solo su Windows.": (
        "Reading the protected token is only supported on Windows."
    ),
    "Formato impostazioni non riconosciuto.": "Unrecognized settings format.",
    "Uno o più file selezionati non sono più disponibili.": (
        "One or more selected files are no longer available."
    ),
    "Per riprendere un upload seleziona un solo file sorgente.": (
        "Select a single source file to resume an upload."
    ),
    "Preparazione upload…": "Preparing upload…",
    "Upload in coda: {count}": "Uploads queued: {count}",
    "Upload aggiunto alla coda ({count}).": "Upload added to the queue ({count}).",
    "Upload completato; batch in coda: {count}.": (
        "Upload complete; batches queued: {count}."
    ),
    "Seleziona un file incompleto nell'archivio.": (
        "Select an incomplete file from the archive."
    ),
    "Il file selezionato non è incompleto.": "The selected file is not incomplete.",
    "Seleziona il file originale da riprendere": "Select the original file to resume",
    "Annullamento in corso; attendo la richiesta Discord corrente…": (
        "Cancelling; waiting for the current Discord request to finish…"
    ),
    "Upload annullato dall'utente.": "Upload cancelled by the user.",
    "Il file selezionato non corrisponde all'originale (dimensione o SHA-256 diversi).": (
        "The selected file does not match the original (size or SHA-256 differs)."
    ),
    "Il file sorgente è cambiato durante la lettura.": (
        "The source file changed while being read."
    ),
    "Il file è cambiato durante l'upload; la verifica SHA-256 non coincide.": (
        "The file changed during upload; the SHA-256 check does not match."
    ),
    "Impossibile inizializzare l'indice dell'upload.": (
        "Could not initialize the upload index."
    ),
    "Sincronizzazione del canale Discord…": "Syncing the Discord channel…",
    "Sincronizzazione: pagina {page}, {count} messaggi": (
        "Syncing: page {page}, {count} messages"
    ),
    "Seleziona un file dall'archivio.": "Select a file from the archive.",
    "Download non disponibile": "Download unavailable",
    "Download cartella non disponibile": "Folder download unavailable",
    "Seleziona una cartella dell'archivio.": "Select an archive folder.",
    "Nome non valido per l'esportazione: {name}": (
        "Invalid name for export: {name}"
    ),
    "Un file della cartella non è più presente nell'indice.": (
        "A folder file is no longer present in the index."
    ),
    "Completa o riprendi tutti i file prima di scaricare la cartella "
    "({count} incompleti):\n{files}": (
        "Complete or resume all files before downloading the folder "
        "({count} incomplete):\n{files}"
    ),
    "Un file non appartiene alla cartella selezionata.": (
        "A file does not belong to the selected folder."
    ),
    "Percorso di esportazione duplicato: {name}": (
        "Duplicate export path: {name}"
    ),
    "Seleziona la destinazione della cartella": "Choose a destination for the folder",
    "La cartella di destinazione esiste già: {path}": (
        "The destination folder already exists: {path}"
    ),
    "Download cartella: {name}": "Downloading folder: {name}",
    "Il client Discord non è disponibile.": "The Discord client is unavailable.",
    "Errore durante la pulizia temporanea: {error}": (
        "Temporary cleanup failed: {error}"
    ),
    "Cartella scaricata e verificata: {path}": (
        "Folder downloaded and verified: {path}"
    ),
    "Download cartella completato": "Folder download completed",
    "Cartella salvata e verificata:\n{path}": (
        "Folder saved and verified:\n{path}"
    ),
    "Download cartella non riuscito: {error}": "Folder download failed: {error}",
    "Il file non è completo nell'archivio.": "The file is incomplete in the archive.",
    "Salva file": "Save file",
    "Indice incompleto: manca una o più parti del file.": (
        "Incomplete index: one or more file parts are missing."
    ),
    "Download: {name}": "Downloading: {name}",
    "Download parte {part}/{total}": "Downloading part {part}/{total}",
    "Allegato della parte {part} non trovato su Discord.": (
        "Discord attachment for part {part} was not found."
    ),
    "Dimensione errata per la parte {part}.": "Incorrect size for part {part}.",
    "Download della parte incompleto.": "Part download is incomplete.",
    "La dimensione del file ricomposto non coincide.": (
        "The reconstructed file size does not match."
    ),
    "Verifica SHA-256 fallita: il file ricomposto non è integro.": (
        "SHA-256 verification failed: the reconstructed file is corrupted."
    ),
    "Seleziona un elemento dall'archivio.": "Select an archive entry.",
    "Rimuovi indice": "Remove index",
    "Rimuovere '{name}' solo dall'indice locale?\nGli allegati su Discord non verranno eliminati.": (
        "Remove '{name}' from the local index only?\nDiscord attachments will not be deleted."
    ),
    "Elemento rimosso dall'indice locale.": "Entry removed from the local index.",
    "Svuota indice": "Clear index",
    "Rimuovere tutti gli elementi solo dall'indice locale? I file su Discord resteranno intatti.": (
        "Remove all entries from the local index only? Files on Discord will remain untouched."
    ),
    "Indice locale svuotato.": "Local index cleared.",
    "Impossibile eliminare": "Cannot delete",
    "Non ci sono messaggi Discord indicizzati per questo file. Sincronizza l'archivio prima di tentare l'eliminazione remota.": (
        "No Discord messages are indexed for this file. Sync the archive before trying to delete it remotely."
    ),
    "Elimina da Discord": "Delete from Discord",
    "Eliminare '{name}' e le sue {parts} parti dal canale Discord?\nQuesta operazione non si può annullare.": (
        "Delete '{name}' and its {parts} parts from the Discord channel?\nThis action cannot be undone."
    ),
    "Eliminazione da Discord: {name}": "Deleting from Discord: {name}",
    "Seleziona un elemento dalla cronologia.": "Select an upload history entry.",
    "Eliminare la voce selezionata?": "Delete the selected history entry?",
    "Svuotare tutta la cronologia upload?": "Clear the entire upload history?",
    "In corso": "In progress",
    "Completato": "Completed",
    "Errore": "Failed",
    "Annullato": "Cancelled",
    "Interrotto": "Interrupted",
    "Discord": "Discord",
    "Completo": "Complete",
    "Incompleto": "Incomplete",
    "Nessun file selezionato": "No files selected",
    "{count} file | {size}": "{count} file(s) | {size}",
    "Upload terminato con {count} errore/i.": "Upload finished with {count} error(s).",
    "Operazione in corso": "Operation in progress",
    "Un'operazione è ancora in corso. Chiudendo l'app potrebbe "
    "essere interrotta. Vuoi uscire comunque?": (
        "An operation is still in progress. Closing the app may interrupt it. "
        "Exit anyway?"
    ),
    "Upload annullato; le parti caricate sono conservate.": (
        "Upload cancelled; uploaded parts have been kept."
    ),
    "Upload annullato": "Upload cancelled",
    "Se un file è incompleto, puoi riprenderlo dall'archivio.": (
        "You can resume any incomplete file from the archive."
    ),
    "Upload completato.": "Upload completed.",
    "Upload completato": "Upload completed",
    "Upload terminato": "Upload finished",
    "Sincronizzazione completata: {complete} completi, {incomplete} incompleti/non trovati.": (
        "Sync complete: {complete} complete, {incomplete} incomplete/not found."
    ),
    "Sincronizzazione non riuscita: {error}": "Sync failed: {error}",
    "Sincronizzazione non riuscita": "Sync failed",
    "Download completato e verificato.": "Download completed and verified.",
    "File salvato e verificato:\n{path}": "File saved and verified:\n{path}",
    "File eliminato da Discord: {name}": "Deleted from Discord: {name}",
    "Eliminato da Discord:\n{name}": "Deleted from Discord:\n{name}",
    "Eliminazione non riuscita: {error}": "Deletion failed: {error}",
    "Eliminazione non riuscita": "Deletion failed",
    "{error}\n\nL'indice locale è stato conservato. Usa Aggiorna archivio per riallinearlo.": (
        "{error}\n\nThe local index was kept. Use Sync archive to reconcile it."
    ),
    "Operazione non riuscita: {error}": "Operation failed: {error}",
    "Operazione non riuscita": "Operation failed",
    "Pronto": "Ready",
    "File corrente: {name} — {current} / {total}": (
        "Current file: {name} — {current} / {total}"
    ),
    "Batch: {current} / {total}": "Batch: {current} / {total}",
    "Velocità: {speed}": "Speed: {speed}",
    "ETA: {eta}": "ETA: {eta}",
    "Impostazioni Discord": "Discord settings",
    "File non disponibile: {error}": "File unavailable: {error}",
}


SPANISH = {
    "Lingua": "Idioma",
    "Archivio Discord — Lollipop": "Lollipop — Archivo de Discord",
    "Gestione archivio Discord": "Gestión de archivos de Discord",
    "Impostazioni bot": "Configuración del bot",
    "Nuovo upload": "Nueva carga",
    "Cerca": "Buscar",
    "Cerca:": "Buscar:",
    "Lettera:": "Empieza por:",
    "Tutte": "Todas",
    "Cerca": "Buscar",
    "Mostra tutti": "Mostrar todo",
    "Carica": "Cargar",
    "Continua": "Continuar",
    "Annulla": "Cancelar",
    "Archivio": "Archivo",
    "Cronologia upload": "Historial de cargas",
    "Gruppo": "Grupo",
    "Canale": "Canal",
    "Cartella": "Carpeta",
    "Nuova cartella": "Nueva carpeta",
    "Crea cartella": "Crear carpeta",
    "Aggiorna archivio": "Sincronizar archivo",
    "Scarica selezionato": "Descargar seleccionado",
    "Riprendi": "Reanudar",
    "Elimina cronologia": "Eliminar historial",
    "Svuota cronologia": "Vaciar historial",
    "Scegli file…": "Elegir archivos…",
    "Scegli cartella…": "Elegir carpeta…",
    "Esci": "Salir",
    "Sincronizza archivio": "Sincronizar archivo",
    "Informazioni su Lollipop": "Acerca de Lollipop",
    "Impostazioni lingua": "Preferencias de idioma",
    "Pronto": "Listo",
    "Nessun file selezionato": "Ningún archivo seleccionado",
    "Upload in coda: {count}": "Cargas en cola: {count}",
    "File corrente: —": "Archivo actual: —",
    "Batch: —": "Lote: —",
    "Velocità: —": "Velocidad: —",
    "ETA: —": "Tiempo restante: —",
}

FRENCH = {
    "Lingua": "Langue",
    "Archivio Discord — Lollipop": "Lollipop — Archive Discord",
    "Gestione archivio Discord": "Gestion des fichiers Discord",
    "Impostazioni bot": "Paramètres du bot",
    "Nuovo upload": "Nouvel envoi",
    "Cerca": "Rechercher",
    "Cerca:": "Rechercher :",
    "Lettera:": "Commence par :",
    "Tutte": "Toutes",
    "Mostra tutti": "Tout afficher",
    "Carica": "Envoyer",
    "Continua": "Continuer",
    "Annulla": "Annuler",
    "Archivio": "Archive",
    "Cronologia upload": "Historique des envois",
    "Gruppo": "Groupe",
    "Canale": "Canal",
    "Cartella": "Dossier",
    "Nuova cartella": "Nouveau dossier",
    "Crea cartella": "Créer un dossier",
    "Aggiorna archivio": "Synchroniser l'archive",
    "Scarica selezionato": "Télécharger la sélection",
    "Riprendi": "Reprendre",
    "Elimina cronologia": "Supprimer l'historique",
    "Svuota cronologia": "Effacer l'historique",
    "Scegli file…": "Choisir des fichiers…",
    "Scegli cartella…": "Choisir un dossier…",
    "Esci": "Quitter",
    "Sincronizza archivio": "Synchroniser l'archive",
    "Informazioni su Lollipop": "À propos de Lollipop",
    "Impostazioni lingua": "Préférences linguistiques",
    "Pronto": "Prêt",
    "Nessun file selezionato": "Aucun fichier sélectionné",
    "Upload in coda: {count}": "Envois en attente : {count}",
    "File corrente: —": "Fichier actuel : —",
    "Batch: —": "Lot : —",
    "Velocità: —": "Vitesse : —",
    "ETA: —": "Temps restant : —",
}

GERMAN = {
    "Lingua": "Sprache",
    "Archivio Discord — Lollipop": "Lollipop — Discord-Archiv",
    "Gestione archivio Discord": "Discord-Dateiverwaltung",
    "Impostazioni bot": "Bot-Einstellungen",
    "Nuovo upload": "Neuer Upload",
    "Cerca": "Suchen",
    "Cerca:": "Suchen:",
    "Lettera:": "Beginnt mit:",
    "Tutte": "Alle",
    "Mostra tutti": "Alle anzeigen",
    "Carica": "Hochladen",
    "Continua": "Weiter",
    "Annulla": "Abbrechen",
    "Archivio": "Archiv",
    "Cronologia upload": "Upload-Verlauf",
    "Gruppo": "Gruppe",
    "Canale": "Kanal",
    "Cartella": "Ordner",
    "Nuova cartella": "Neuer Ordner",
    "Crea cartella": "Ordner erstellen",
    "Aggiorna archivio": "Archiv synchronisieren",
    "Scarica selezionato": "Auswahl herunterladen",
    "Riprendi": "Fortsetzen",
    "Elimina cronologia": "Verlauf löschen",
    "Svuota cronologia": "Verlauf leeren",
    "Scegli file…": "Dateien auswählen…",
    "Scegli cartella…": "Ordner auswählen…",
    "Esci": "Beenden",
    "Sincronizza archivio": "Archiv synchronisieren",
    "Informazioni su Lollipop": "Über Lollipop",
    "Impostazioni lingua": "Spracheinstellungen",
    "Pronto": "Bereit",
    "Nessun file selezionato": "Keine Datei ausgewählt",
    "Upload in coda: {count}": "Uploads in Warteschlange: {count}",
    "File corrente: —": "Aktuelle Datei: —",
    "Batch: —": "Stapel: —",
    "Velocità: —": "Geschwindigkeit: —",
    "ETA: —": "Restzeit: —",
}

PORTUGUESE = {
    "Lingua": "Idioma",
    "Archivio Discord — Lollipop": "Lollipop — Arquivo do Discord",
    "Gestione archivio Discord": "Gestão de arquivos do Discord",
    "Impostazioni bot": "Configurações do bot",
    "Nuovo upload": "Novo envio",
    "Cerca": "Pesquisar",
    "Cerca:": "Pesquisar:",
    "Lettera:": "Começa com:",
    "Tutte": "Todas",
    "Mostra tutti": "Mostrar tudo",
    "Carica": "Enviar",
    "Continua": "Continuar",
    "Annulla": "Cancelar",
    "Archivio": "Arquivo",
    "Cronologia upload": "Histórico de envios",
    "Gruppo": "Grupo",
    "Canale": "Canal",
    "Cartella": "Pasta",
    "Nuova cartella": "Nova pasta",
    "Crea cartella": "Criar pasta",
    "Aggiorna archivio": "Sincronizar arquivo",
    "Scarica selezionato": "Baixar selecionado",
    "Riprendi": "Retomar",
    "Elimina cronologia": "Excluir histórico",
    "Svuota cronologia": "Limpar histórico",
    "Scegli file…": "Escolher arquivos…",
    "Scegli cartella…": "Escolher pasta…",
    "Esci": "Sair",
    "Sincronizza archivio": "Sincronizar arquivo",
    "Informazioni su Lollipop": "Sobre o Lollipop",
    "Impostazioni lingua": "Preferências de idioma",
    "Pronto": "Pronto",
    "Nessun file selezionato": "Nenhum arquivo selecionado",
    "Upload in coda: {count}": "Envios na fila: {count}",
    "File corrente: —": "Arquivo atual: —",
    "Batch: —": "Lote: —",
    "Velocità: —": "Velocidade: —",
    "ETA: —": "Tempo restante: —",
}

TRANSLATIONS = {
    "en": ENGLISH,
    "es": SPANISH,
    "fr": FRENCH,
    "de": GERMAN,
    "pt": PORTUGUESE,
}


def language_name(language: str) -> str:
    return LANGUAGE_NAMES.get(language, LANGUAGE_NAMES["it"])


def translate(text: str, language: str, **values: Any) -> str:
    if language == "it":
        translated = text
    else:
        translated = TRANSLATIONS.get(language, ENGLISH).get(text)
        if translated is None:
            translated = ENGLISH.get(text, text)
    return translated.format(**values) if values else translated
