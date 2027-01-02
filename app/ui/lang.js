/* ---------- ModHub in more languages ----------
   One line each: English | Español | Deutsch | Français | Português | 中文 | Bahasa Melayu. {0} is a name or number.
   Anything not listed stays in English. First drafts: players who speak the language should check them. */
const LANG_CODES = ["en", "es", "de", "fr", "pt", "zh", "ms"];
const LANG_ROWS = `
Home|Inicio|Start|Accueil|Início|首页|Laman utama
Install|Instalar|Installieren|Installer|Instalar|安装|Pasang
Settings|Ajustes|Einstellungen|Paramètres|Configurações|设置|Tetapan
Search|Buscar|Suchen|Rechercher|Pesquisar|搜索|Cari
How to use|Cómo usarlo|So geht's|Mode d'emploi|Como usar|使用说明|Cara guna
What's new|Novedades|Neuigkeiten|Nouveautés|Novidades|更新内容|Apa yang baharu
Give feedback|Enviar opinión|Feedback geben|Donner son avis|Enviar opinião|提供反馈|Beri maklum balas
Good morning|Buenos días|Guten Morgen|Bonjour|Bom dia|早上好|Selamat pagi
Good afternoon|Buenas tardes|Guten Tag|Bon après-midi|Boa tarde|下午好|Selamat petang
Good evening|Buenas noches|Guten Abend|Bonsoir|Boa noite|晚上好|Selamat malam
Up late?|¿Aún despierto?|Noch wach?|Encore debout ?|Acordado até tarde?|还没睡？|Belum tidur?
Share a modpack|Compartir un modpack|Modpack teilen|Partager un modpack|Compartilhar um modpack|分享整合包|Kongsi pek mod
Mod updates|Actualizaciones de mods|Mod-Updates|Mises à jour des mods|Atualizações de mods|模组更新|Kemas kini mod
Check now|Comprobar ahora|Jetzt prüfen|Vérifier|Verificar agora|立即检查|Semak sekarang
Check again|Comprobar otra vez|Erneut prüfen|Vérifier à nouveau|Verificar de novo|再次检查|Semak semula
Update all|Actualizar todo|Alle aktualisieren|Tout mettre à jour|Atualizar tudo|全部更新|Kemas kini semua
See all|Ver todas|Alle ansehen|Tout voir|Ver todas|查看全部|Lihat semua
Nothing installed yet|Aún no hay nada instalado|Noch nichts installiert|Rien d'installé pour l'instant|Nada instalado ainda|还没有安装任何内容|Belum ada yang dipasang
Install my mods|Instalar mis mods|Meine Mods installieren|Installer mes mods|Instalar meus mods|安装我的模组|Pasang mod saya
New this month|Nuevo este mes|Neu diesen Monat|Nouveau ce mois-ci|Novo este mês|本月新增|Baharu bulan ini
Just updated|Recién actualizados|Gerade aktualisiert|Mis à jour récemment|Atualizados agora|刚刚更新|Baru dikemas kini
Welcome back|Hola de nuevo|Willkommen zurück|Content de te revoir|Bem-vindo de volta|欢迎回来|Selamat kembali
Share|Compartir|Teilen|Partager|Compartilhar|分享|Kongsi
Mods|Mods|Mods|Mods|Mods|模组|Mod
Resource packs|Paquetes de recursos|Ressourcenpakete|Packs de ressources|Pacotes de recursos|资源包|Pek sumber
Shaders|Shaders|Shader|Shaders|Shaders|光影|Shader
Performance boost|Más rendimiento|Mehr Leistung|Plus de performances|Mais desempenho|性能提升|Tingkatkan prestasi
Any loader|Cualquier loader|Jeder Loader|Tous les loaders|Qualquer loader|任意加载器|Mana-mana loader
Add|Añadir|Hinzufügen|Ajouter|Adicionar|添加|Tambah
Remove|Quitar|Entfernen|Retirer|Remover|移除|Buang
Minecraft version|Versión de Minecraft|Minecraft-Version|Version de Minecraft|Versão do Minecraft|Minecraft 版本|Versi Minecraft
Loadout|Conjunto|Loadout|Ensemble|Conjunto|配置|Set
On this computer|En este ordenador|Auf diesem Computer|Sur cet ordinateur|Neste computador|已在此电脑上|Pada komputer ini
Show other launchers|Ver otros launchers|Andere Launcher anzeigen|Voir d'autres launchers|Mostrar outros launchers|显示其他启动器|Tunjuk pelancar lain
Mods folder|Carpeta de mods|Mods-Ordner|Dossier des mods|Pasta de mods|模组文件夹|Folder mod
Browse|Examinar|Durchsuchen|Parcourir|Procurar|浏览|Semak imbas
Change|Cambiar|Ändern|Changer|Alterar|更改|Tukar
Your settings|Tus ajustes|Deine Einstellungen|Tes réglages|Suas configurações|你的设置|Tetapan anda
Install mods|Instalar mods|Mods installieren|Installer les mods|Instalar mods|安装模组|Pasang mod
More options|Más opciones|Weitere Optionen|Plus d'options|Mais opções|更多选项|Lagi pilihan
Mod loader|Cargador de mods|Mod-Loader|Chargeur de mods|Carregador de mods|模组加载器|Pemuat mod
Name in your launcher|Nombre en tu launcher|Name im Launcher|Nom dans ton launcher|Nome no seu launcher|在启动器中的名称|Nama dalam pelancar
Check what's available without installing|Ver qué está disponible sin instalar|Nur prüfen, was verfügbar ist|Voir ce qui est disponible sans installer|Ver o que está disponível sem instalar|仅检查可用性，不安装|Semak tanpa memasang
Show details|Ver detalles|Details anzeigen|Voir les détails|Mostrar detalhes|显示详情|Tunjuk butiran
Show in folder|Mostrar en la carpeta|Im Ordner zeigen|Afficher dans le dossier|Mostrar na pasta|在文件夹中显示|Tunjuk dalam folder
Show folder|Abrir carpeta|Ordner zeigen|Ouvrir le dossier|Mostrar pasta|打开文件夹|Tunjuk folder
Ready|Listo|Bereit|Prêt|Pronto|就绪|Sedia
Needs you|Te necesita|Braucht dich|À toi de jouer|Precisa de você|需要你处理|Perlukan anda
Skipped|Omitido|Übersprungen|Ignoré|Ignorado|已跳过|Dilangkau
Sync settings|Sincronizar ajustes|Einstellungen abgleichen|Synchroniser les réglages|Sincronizar configurações|同步设置|Segerak tetapan
Update|Actualizar|Aktualisieren|Mettre à jour|Atualizar|更新|Kemas kini
What changed|Qué ha cambiado|Was sich geändert hat|Ce qui a changé|O que mudou|更改内容|Apa yang berubah
Tools|Herramientas|Werkzeuge|Outils|Ferramentas|工具|Alat
Build a fresh pack|Crear un pack nuevo|Neues Pack erstellen|Créer un nouveau pack|Criar um novo pacote|重新构建整合包|Bina pek baharu
Time machine|Máquina del tiempo|Zeitmaschine|Machine à remonter le temps|Máquina do tempo|时光机|Mesin masa
Mod settings|Ajustes de los mods|Mod-Einstellungen|Réglages des mods|Configurações dos mods|模组设置|Tetapan mod
Close|Cerrar|Schließen|Fermer|Fechar|关闭|Tutup
Cancel|Cancelar|Abbrechen|Annuler|Cancelar|取消|Batal
Save|Guardar|Speichern|Enregistrer|Salvar|保存|Simpan
Not now|Ahora no|Nicht jetzt|Pas maintenant|Agora não|以后再说|Bukan sekarang
Try again|Reintentar|Erneut versuchen|Réessayer|Tentar de novo|重试|Cuba lagi
Continue|Continuar|Weiter|Continuer|Continuar|继续|Teruskan
Make ModHub look and work the way you like.|Haz que ModHub sea como tú quieras.|Mach ModHub so, wie du es magst.|Adapte ModHub à tes goûts.|Deixe o ModHub do seu jeito.|把 ModHub 调成你喜欢的样子。|Ubah ModHub mengikut citarasa anda.
Appearance|Apariencia|Aussehen|Apparence|Aparência|外观|Penampilan
Sound effects|Efectos de sonido|Soundeffekte|Effets sonores|Efeitos sonoros|音效|Kesan bunyi
Colours|Colores|Farben|Couleurs|Cores|颜色|Warna
Mode|Modo|Modus|Mode|Modo|模式|Mod paparan
Dark|Oscuro|Dunkel|Sombre|Escuro|深色|Gelap
Light|Claro|Hell|Clair|Claro|浅色|Cerah
Colour|Color|Farbe|Couleur|Cor|颜色|Warna
Background|Fondo|Hintergrund|Arrière-plan|Fundo|背景|Latar
Layout|Diseño|Layout|Disposition|Layout|布局|Susun atur
Corners|Esquinas|Ecken|Coins|Cantos|圆角|Bucu
Sidebar|Barra lateral|Seitenleiste|Barre latérale|Barra lateral|侧边栏|Bar sisi
Size|Tamaño|Größe|Taille|Tamanho|大小|Saiz
Animations|Animaciones|Animationen|Animations|Animações|动画|Animasi
Off|No|Aus|Désactivé|Desligado|关闭|Mati
On|Sí|An|Activé|Ligado|开启|Hidup
Reset to default|Restablecer|Zurücksetzen|Réinitialiser|Restaurar padrão|恢复默认|Tetapkan semula
Language and accessibility|Idioma y accesibilidad|Sprache und Barrierefreiheit|Langue et accessibilité|Idioma e acessibilidade|语言与辅助功能|Bahasa dan kebolehcapaian
Make ModHub easier to read, hear and use.|Haz que ModHub sea más fácil de leer, oír y usar.|ModHub leichter lesen, hören und bedienen.|Rends ModHub plus facile à lire, entendre et utiliser.|Deixe o ModHub mais fácil de ler, ouvir e usar.|让 ModHub 更易读、易听、易用。|Jadikan ModHub lebih mudah dibaca, didengar dan digunakan.
Language|Idioma|Sprache|Langue|Idioma|语言|Bahasa
Text size|Tamaño del texto|Textgröße|Taille du texte|Tamanho do texto|文字大小|Saiz teks
High contrast|Alto contraste|Hoher Kontrast|Contraste élevé|Alto contraste|高对比度|Kontras tinggi
Colour-blind friendly|Apto para daltónicos|Farbenblind-freundlich|Adapté aux daltoniens|Amigável para daltônicos|色盲友好|Mesra buta warna
Less motion|Menos movimiento|Weniger Bewegung|Moins d'animations|Menos movimento|减少动态效果|Kurang gerakan
Quieter sounds|Sonidos más suaves|Leisere Töne|Sons plus doux|Sons mais baixos|更轻的音效|Bunyi lebih perlahan
Updates|Actualizaciones|Updates|Mises à jour|Atualizações|更新|Kemas kini
Update now|Actualizar ahora|Jetzt aktualisieren|Mettre à jour|Atualizar agora|立即更新|Kemas kini sekarang
Storage|Almacenamiento|Speicher|Stockage|Armazenamento|存储|Storan
See what takes up space, and clear out what you don't need.|Mira qué ocupa espacio y borra lo que no necesites.|Sieh, was Platz braucht, und räume auf.|Vois ce qui prend de la place et fais le tri.|Veja o que ocupa espaço e limpe o que não precisa.|查看占用空间的内容，清理不需要的部分。|Lihat apa yang guna ruang, dan buang yang tidak perlu.
See what's using space|Ver qué ocupa espacio|Speicherplatz ansehen|Voir l'espace utilisé|Ver o que ocupa espaço|查看空间占用|Lihat penggunaan ruang
Save a backup|Guardar una copia|Backup speichern|Enregistrer une sauvegarde|Salvar um backup|保存备份|Simpan sandaran
Restore from a backup|Restaurar una copia|Backup wiederherstellen|Restaurer une sauvegarde|Restaurar um backup|从备份恢复|Pulih dari sandaran
Launcher folders|Carpetas de launchers|Launcher-Ordner|Dossiers des launchers|Pastas dos launchers|启动器文件夹|Folder pelancar
Save folders|Guardar carpetas|Ordner speichern|Enregistrer les dossiers|Salvar pastas|保存文件夹|Simpan folder
About|Acerca de|Über|À propos|Sobre|关于|Perihal
Stop ModHub|Cerrar ModHub|ModHub beenden|Quitter ModHub|Encerrar o ModHub|停止 ModHub|Hentikan ModHub
Remove ModHub|Desinstalar ModHub|ModHub entfernen|Désinstaller ModHub|Remover o ModHub|卸载 ModHub|Buang ModHub
Wait for it|Esperar|Darauf warten|Attendre|Esperar|等它发布|Tunggu
Skip it|Omitir|Überspringen|L'ignorer|Pular|跳过|Langkau
Find something similar|Buscar algo parecido|Ähnliches finden|Trouver un équivalent|Achar algo parecido|查找类似模组|Cari yang serupa
Port it|Adaptarlo|Portieren|Le porter|Portar|移植|Port mod ini
Use this instead|Usar este|Stattdessen nehmen|Utiliser celui-ci|Usar este|改用这个|Guna ini
{0} of {1} mods ready|{0} de {1} mods listos|{0} von {1} Mods bereit|{0} mods prêts sur {1}|{0} de {1} mods prontos|{1} 个模组中 {0} 个就绪|{0} daripada {1} mod sedia
Install the {0} that are ready|Instalar los {0} listos|Die {0} fertigen installieren|Installer les {0} prêts|Instalar os {0} prontos|安装就绪的 {0} 个|Pasang {0} yang sedia
Update to {0}|Actualizar a {0}|Auf {0} aktualisieren|Mettre à jour vers {0}|Atualizar para {0}|更新到 {0}|Kemas kini ke {0}
Checked {0}|Comprobado {0}|Geprüft {0}|Vérifié {0}|Verificado {0}|检查于 {0}|Disemak {0}
Updated {0}|Actualizado {0}|Aktualisiert {0}|Mis à jour {0}|Atualizado {0}|更新于 {0}|Dikemas kini {0}
{0} mods|{0} mods|{0} Mods|{0} mods|{0} mods|{0} 个模组|{0} mod
1 mod|1 mod|1 Mod|1 mod|1 mod|1 个模组|1 mod
Popular for {0}|Populares para {0}|Beliebt für {0}|Populaires pour {0}|Populares para {0}|{0} 热门|Popular untuk {0}
Install {0} mods to {1}|Instalar {0} mods en {1}|{0} Mods in {1} installieren|Installer {0} mods dans {1}|Instalar {0} mods em {1}|将 {0} 个模组安装到 {1}|Pasang {0} mod ke {1}
Reset|Restablecer|Zurücksetzen|Réinitialiser|Redefinir|重置|Tetapkan semula
Back|Volver|Zurück|Retour|Voltar|返回|Kembali
Update pack|Actualizar pack|Pack aktualisieren|Mettre à jour le pack|Atualizar pack|更新整合包|Kemas kini pek
Updating|Actualizando|Wird aktualisiert|Mise à jour|Atualizando|正在更新|Mengemas kini
Adds {0}. Keeps the {1} you added.|Añade {0}. Conserva {1} que añadiste.|Neu: {0}. Behält {1}, die du hinzugefügt hast.|Ajoute {0}. Garde {1} que tu as ajoutés.|Adiciona {0}. Mantém {1} que você adicionou.|新增 {0}。保留你添加的 {1}。|Menambah {0}. Mengekalkan {1} yang anda tambah.
Adds {0}.|Añade {0}.|Neu: {0}.|Ajoute {0}.|Adiciona {0}.|新增 {0}。|Menambah {0}.
The same mods, with small changes.|Los mismos mods, con pequeños cambios.|Dieselben Mods mit kleinen Änderungen.|Les mêmes mods, avec de petits changements.|Os mesmos mods, com pequenas mudanças.|模组相同，仅有小改动。|Mod yang sama dengan perubahan kecil.
Nothing's needed fixing lately. ModHub checks your mods whenever they change.|Últimamente no hubo nada que arreglar. ModHub revisa tus mods cada vez que cambian.|Zuletzt gab es nichts zu reparieren. ModHub prüft deine Mods bei jeder Änderung.|Rien à réparer récemment. ModHub vérifie tes mods à chaque changement.|Nada precisou de conserto ultimamente. O ModHub verifica seus mods sempre que eles mudam.|最近没有需要修复的问题。模组有变动时 ModHub 都会检查。|Tiada apa perlu dibaiki baru-baru ini. ModHub menyemak mod anda setiap kali ia berubah.
For Minecraft {0} with {1}|Para Minecraft {0} con {1}|Für Minecraft {0} mit {1}|Pour Minecraft {0} avec {1}|Para Minecraft {0} com {1}|适用于 Minecraft {0}（{1}）|Untuk Minecraft {0} dengan {1}
Popular with ModHub players|Populares entre jugadores de ModHub|Beliebt bei ModHub-Spielern|Populaires chez les joueurs ModHub|Populares entre jogadores do ModHub|ModHub 玩家喜爱|Popular dalam kalangan pemain ModHub
For Minecraft|Para Minecraft|Für Minecraft|Pour Minecraft|Para Minecraft|适用于 Minecraft|Untuk Minecraft
{0} downloads|{0} descargas|{0} Downloads|{0} téléchargements|{0} downloads|{0} 次下载|{0} muat turun
Your mods ({0})|Tus mods ({0})|Deine Mods ({0})|Tes mods ({0})|Seus mods ({0})|你的模组（{0}）|Mod anda ({0})
ModHub checks for updates every few hours.|ModHub busca actualizaciones cada pocas horas.|ModHub sucht alle paar Stunden nach Updates.|ModHub cherche des mises à jour toutes les quelques heures.|O ModHub procura atualizações a cada poucas horas.|ModHub 每隔几小时检查一次更新。|ModHub menyemak kemas kini setiap beberapa jam.
ModHub finds these on its own. Change them only if you moved a launcher.|ModHub las encuentra solo. Cámbialas solo si moviste un launcher.|ModHub findet sie selbst. Ändere sie nur, wenn du einen Launcher verschoben hast.|ModHub les trouve tout seul. Change-les seulement si tu as déplacé un launcher.|O ModHub encontra sozinho. Mude só se você moveu um launcher.|ModHub 会自动找到这些文件夹。只有移动过启动器才需要更改。|ModHub mencarinya sendiri. Ubah hanya jika anda memindahkan pelancar.
ModHub keeps running in the background until you stop it.|ModHub sigue en segundo plano hasta que lo cierres.|ModHub läuft im Hintergrund weiter, bis du es beendest.|ModHub continue en arrière-plan jusqu'à ce que tu le quittes.|O ModHub continua em segundo plano até você encerrar.|ModHub 会在后台运行，直到你停止它。|ModHub terus berjalan di latar belakang sehingga anda menghentikannya.
Back to top|Volver arriba|Nach oben|Haut de page|Voltar ao topo|回到顶部|Kembali ke atas
This translation is a first draft, and longer texts are still in English. Spotted a mistake? Give feedback from the sidebar.|Esta traducción es un primer borrador y los textos largos siguen en inglés. ¿Viste un error? Envía tu opinión desde el menú.|Diese Übersetzung ist ein erster Entwurf, längere Texte sind noch auf Englisch. Fehler gefunden? Gib Feedback über die Seitenleiste.|Cette traduction est une première version, et les textes longs sont encore en anglais. Une erreur ? Donne ton avis depuis le menu.|Esta tradução é um primeiro rascunho, e textos longos ainda estão em inglês. Viu um erro? Envie sua opinião pelo menu.|这是翻译初稿，较长的文字仍为英文。发现错误？请从侧边栏提供反馈。|Terjemahan ini draf pertama, dan teks panjang masih dalam bahasa Inggeris. Jumpa kesilapan? Beri maklum balas dari bar sisi.
Changes save right away. Reset brings back how it was before ModHub.|Los cambios se guardan al momento. Restablecer lo deja como antes de ModHub.|Änderungen werden sofort gespeichert. Zurücksetzen stellt den Stand vor ModHub wieder her.|Les changements sont enregistrés aussitôt. Réinitialiser remet tout comme avant ModHub.|As mudanças são salvas na hora. Redefinir volta ao que era antes do ModHub.|更改会立即保存。重置会恢复到 ModHub 修改之前的样子。|Perubahan disimpan serta-merta. Tetapkan semula mengembalikan keadaan sebelum ModHub.
Search {0} settings|Buscar en {0} ajustes|{0} Einstellungen durchsuchen|Rechercher dans {0} paramètres|Pesquisar {0} configurações|搜索 {0} 项设置|Cari {0} tetapan
Find mods|Buscar mods|Mods finden|Trouver des mods|Buscar mods|查找模组|Cari mod
My mods|Mis mods|Meine Mods|Mes mods|Meus mods|我的模组|Mod saya
Installed|Instalado|Installiert|Installé|Instalado|已安装|Dipasang
Port a mod|Adaptar un mod|Mod portieren|Porter un mod|Portar um mod|移植模组|Port mod
Your modpacks|Tus modpacks|Deine Modpacks|Tes modpacks|Seus modpacks|你的整合包|Pek mod anda
New modpack|Nuevo modpack|Neues Modpack|Nouveau modpack|Novo modpack|新建整合包|Pek mod baharu
+ New modpack|+ Nuevo modpack|+ Neues Modpack|+ Nouveau modpack|+ Novo modpack|+ 新建整合包|+ Pek mod baharu
Here's where your modpack is at, and what to do next.|Así va tu modpack y esto es lo siguiente que puedes hacer.|So steht es um dein Modpack, und das kommt als Nächstes.|Voici où en est ton modpack, et la suite.|Veja como está seu modpack e o que fazer agora.|你的整合包现状，以及下一步做什么。|Inilah keadaan pek mod anda dan langkah seterusnya.
Ready to play|Listo para jugar|Bereit zum Spielen|Prêt à jouer|Pronto para jogar|可以开始玩了|Sedia untuk dimainkan
Ready to install|Listo para instalar|Bereit zum Installieren|Prêt à installer|Pronto para instalar|可以安装了|Sedia untuk dipasang
Add your first mods|Añade tus primeros mods|Füge deine ersten Mods hinzu|Ajoute tes premiers mods|Adicione seus primeiros mods|添加你的第一批模组|Tambah mod pertama anda
Look through popular mods, or bring in the ones you already play with.|Mira los mods populares o trae los que ya usas.|Stöbere in beliebten Mods oder übernimm die, mit denen du schon spielst.|Parcours les mods populaires, ou importe ceux que tu utilises déjà.|Veja os mods populares ou traga os que você já usa.|浏览热门模组，或导入你正在使用的模组。|Lihat mod popular atau bawa masuk yang sudah anda guna.
Your mods are up to date.|Tus mods están al día.|Deine Mods sind aktuell.|Tes mods sont à jour.|Seus mods estão atualizados.|你的模组都是最新的。|Mod anda terkini.
Check for updates|Buscar actualizaciones|Nach Updates suchen|Chercher des mises à jour|Procurar atualizações|检查更新|Semak kemas kini
Change my mods|Cambiar mis mods|Meine Mods ändern|Changer mes mods|Mudar meus mods|更改我的模组|Tukar mod saya
See my mods|Ver mis mods|Meine Mods ansehen|Voir mes mods|Ver meus mods|查看我的模组|Lihat mod saya
Put my changes in|Aplicar mis cambios|Meine Änderungen übernehmen|Appliquer mes changements|Aplicar minhas mudanças|应用我的更改|Masukkan perubahan saya
{0} updates ready|{0} actualizaciones listas|{0} Updates bereit|{0} mises à jour prêtes|{0} atualizações prontas|{0} 个更新可用|{0} kemas kini sedia
{0} changes to put in|{0} cambios por aplicar|{0} Änderungen zu übernehmen|{0} changements à appliquer|{0} mudanças para aplicar|{0} 项更改待应用|{0} perubahan untuk dimasukkan
See what's new|Ver novedades|Neuerungen ansehen|Voir les nouveautés|Ver novidades|查看更新内容|Lihat apa yang baharu
Also installed|También instalado|Auch installiert|Aussi installé|Também instalado|其他已安装|Turut dipasang
Fixed for you|Arreglado para ti|Für dich repariert|Réparé pour toi|Consertado para você|已为你修复|Dibaiki untuk anda
Problems ModHub found and sorted out|Problemas que ModHub encontró y resolvió|Probleme, die ModHub gefunden und gelöst hat|Problèmes trouvés et réglés par ModHub|Problemas que o ModHub achou e resolveu|ModHub 发现并解决的问题|Masalah yang ModHub temui dan selesaikan
Show all {0}|Ver los {0}|Alle {0} zeigen|Tout voir ({0})|Ver todos ({0})|显示全部 {0} 个|Tunjuk semua {0}
Show fewer|Ver menos|Weniger zeigen|Voir moins|Ver menos|收起|Tunjuk kurang
Stop|Dejar|Stopp|Arrêter|Parar|停止|Berhenti
New and updated mods|Mods nuevos y actualizados|Neue und aktualisierte Mods|Mods nouveaux et mis à jour|Mods novos e atualizados|新发布和更新的模组|Mod baharu dan dikemas kini
Find more mods|Buscar más mods|Mehr Mods finden|Trouver plus de mods|Buscar mais mods|查找更多模组|Cari lagi mod
Popular mods, and ones that go well with yours. Press Add to put one in your modpack.|Mods populares y otros que combinan con los tuyos. Pulsa Añadir para ponerlos en tu modpack.|Beliebte Mods und solche, die zu deinen passen. Mit Hinzufügen kommen sie in dein Modpack.|Des mods populaires, et d'autres qui vont bien avec les tiens. Appuie sur Ajouter pour les mettre dans ton modpack.|Mods populares e outros que combinam com os seus. Aperte Adicionar para colocar no seu modpack.|热门模组，以及与你的模组搭配的模组。点击“添加”即可放入整合包。|Mod popular dan yang sesuai dengan mod anda. Tekan Tambah untuk memasukkannya ke pek mod.
Import mods I already have|Importar mis mods|Vorhandene Mods übernehmen|Importer mes mods|Importar meus mods|导入我已有的模组|Import mod sedia ada
Rename or change picture|Cambiar nombre o imagen|Name oder Bild ändern|Changer le nom ou l'image|Mudar nome ou imagem|更改名称或图片|Tukar nama atau gambar
Boost my FPS|Mejorar mis FPS|Mehr FPS|Booster mes FPS|Aumentar meu FPS|提升 FPS|Tingkatkan FPS
Added|Añadido|Hinzugefügt|Ajouté|Adicionado|已添加|Ditambah
Put your modpack into Minecraft. Answer three questions and ModHub does the rest.|Pon tu modpack en Minecraft. Responde tres preguntas y ModHub hace el resto.|Bring dein Modpack in Minecraft. Beantworte drei Fragen, den Rest macht ModHub.|Mets ton modpack dans Minecraft. Réponds à trois questions et ModHub fait le reste.|Coloque seu modpack no Minecraft. Responda três perguntas e o ModHub faz o resto.|把整合包装进 Minecraft。回答三个问题，其余交给 ModHub。|Masukkan pek mod ke Minecraft. Jawab tiga soalan dan ModHub uruskan selebihnya.
Which modpack?|¿Qué modpack?|Welches Modpack?|Quel modpack ?|Qual modpack?|哪个整合包？|Pek mod yang mana?
Which Minecraft version?|¿Qué versión de Minecraft?|Welche Minecraft-Version?|Quelle version de Minecraft ?|Qual versão do Minecraft?|哪个 Minecraft 版本？|Versi Minecraft yang mana?
Which launcher do you play with?|¿Con qué launcher juegas?|Mit welchem Launcher spielst du?|Avec quel launcher joues-tu ?|Com qual launcher você joga?|你用哪个启动器？|Pelancar mana yang anda guna?
Adds a separate profile, so your normal Minecraft stays as it is.|Añade un perfil aparte, así tu Minecraft normal no cambia.|Legt ein eigenes Profil an, dein normales Minecraft bleibt, wie es ist.|Ajoute un profil séparé, ton Minecraft normal ne change pas.|Cria um perfil separado, seu Minecraft normal continua igual.|新建独立配置，不影响你原来的 Minecraft。|Menambah profil berasingan, jadi Minecraft biasa anda kekal.
Copies the mods into a folder you choose. Works with every launcher.|Copia los mods en la carpeta que elijas. Sirve con todos los launchers.|Kopiert die Mods in einen Ordner deiner Wahl. Geht mit jedem Launcher.|Copie les mods dans le dossier de ton choix. Marche avec tous les launchers.|Copia os mods para a pasta que você escolher. Funciona com todos os launchers.|把模组复制到你选择的文件夹，适用于所有启动器。|Menyalin mod ke folder pilihan anda. Berfungsi dengan semua pelancar.
What you've installed. Open your launcher to play it, and update it from here.|Lo que has instalado. Abre tu launcher para jugar y actualízalo desde aquí.|Was du installiert hast. Zum Spielen öffnest du deinen Launcher, aktualisieren kannst du hier.|Ce que tu as installé. Ouvre ton launcher pour jouer, et mets à jour ici.|O que você instalou. Abra o launcher para jogar e atualize por aqui.|你已安装的内容。打开启动器即可游玩，在这里更新。|Apa yang anda pasang. Buka pelancar untuk bermain dan kemas kini dari sini.
Fix problems|Arreglar problemas|Probleme beheben|Réparer les problèmes|Resolver problemas|修复问题|Baiki masalah
More|Más|Mehr|Plus|Mais|更多|Lagi
Up to date|Al día|Aktuell|À jour|Atualizado|已是最新|Terkini
See the mods inside|Ver los mods|Enthaltene Mods ansehen|Voir les mods|Ver os mods|查看其中的模组|Lihat mod di dalam
Undo changes|Deshacer cambios|Änderungen rückgängig machen|Annuler des changements|Desfazer mudanças|撤销更改|Buat asal perubahan
Mods inside|Mods incluidos|Enthaltene Mods|Mods inclus|Mods incluídos|包含的模组|Mod di dalam
Remove from this list|Quitar de esta lista|Aus dieser Liste entfernen|Retirer de cette liste|Tirar desta lista|从列表中移除|Buang daripada senarai ini
Theme|Tema|Design|Thème|Tema|主题|Tema
Pick how ModHub looks.|Elige el aspecto de ModHub.|Wähle, wie ModHub aussieht.|Choisis l'apparence de ModHub.|Escolha a aparência do ModHub.|选择 ModHub 的外观。|Pilih rupa ModHub.
Show all themes|Ver todos los temas|Alle Designs zeigen|Voir tous les thèmes|Ver todos os temas|显示全部主题|Tunjuk semua tema
Back up your modpacks|Copia de seguridad de tus modpacks|Modpacks sichern|Sauvegarder tes modpacks|Backup dos seus modpacks|备份你的整合包|Sandarkan pek mod anda
Nothing ported yet|Aún no hay adaptaciones|Noch nichts portiert|Rien de porté pour l'instant|Nada portado ainda|还没有移植|Belum ada yang diport
Adds your mods to the version you play in Lunar.|Añade tus mods a la versión que juegas en Lunar.|Fügt deine Mods zu der Version hinzu, die du in Lunar spielst.|Ajoute tes mods à la version que tu joues dans Lunar.|Adiciona seus mods à versão que você joga no Lunar.|将模组加入你在 Lunar 中游玩的版本。|Menambah mod anda ke versi yang anda main dalam Lunar.
Builds a pack to import once. After that, ModHub updates it for you.|Crea un pack que importas una vez. Después, ModHub lo actualiza por ti.|Erstellt ein Pack, das du einmal importierst. Danach hält ModHub es aktuell.|Crée un pack à importer une seule fois. Ensuite, ModHub le met à jour pour toi.|Cria um pacote para importar uma vez. Depois, o ModHub atualiza para você.|生成一个只需导入一次的整合包，之后由 ModHub 为你更新。|Membina pek untuk diimport sekali. Selepas itu, ModHub mengemas kininya untuk anda.
Creates a ready-to-play instance with the right loader.|Crea una instancia lista para jugar con el cargador correcto.|Erstellt eine spielfertige Instanz mit dem richtigen Loader.|Crée une instance prête à jouer avec le bon chargeur.|Cria uma instância pronta para jogar com o carregador certo.|创建带有正确加载器、可直接游玩的实例。|Mencipta instance sedia main dengan pemuat yang betul.
Badlion Client isn't here because it only runs its own built-in mods.|Badlion Client no está aquí porque solo usa sus propios mods.|Badlion Client fehlt hier, weil er nur seine eigenen Mods ausführt.|Badlion Client n'est pas là car il n'utilise que ses propres mods.|O Badlion Client não está aqui porque só roda os próprios mods.|此处没有 Badlion Client，因为它只能运行自带的模组。|Badlion Client tiada di sini kerana ia hanya menjalankan mod sendiri.
ModHub remembers this for next time.|ModHub lo recuerda para la próxima vez.|ModHub merkt sich das fürs nächste Mal.|ModHub s'en souviendra la prochaine fois.|O ModHub lembra disso na próxima vez.|ModHub 会记住此位置。|ModHub mengingati ini untuk lain kali.
Where is {0} on this computer?|¿Dónde está {0} en este ordenador?|Wo ist {0} auf diesem Computer?|Où est {0} sur cet ordinateur ?|Onde está o {0} neste computador?|{0} 在此电脑的什么位置？|Di mana {0} pada komputer ini?
Which one in {0}?|¿Cuál en {0}?|Welche in {0}?|Lequel dans {0} ?|Qual no {0}?|{0} 中的哪一个？|Yang mana dalam {0}?
For other Minecraft versions ({0})|Para otras versiones de Minecraft ({0})|Für andere Minecraft-Versionen ({0})|Pour d'autres versions de Minecraft ({0})|Para outras versões do Minecraft ({0})|其他 Minecraft 版本（{0}）|Untuk versi Minecraft lain ({0})
Pick one above, or choose the folder yourself.|Elige una arriba o busca la carpeta tú mismo.|Wähle oben eine aus oder such den Ordner selbst.|Choisis-en un au-dessus, ou le dossier toi-même.|Escolha uma acima ou a pasta você mesmo.|在上方选择一个，或自行选择文件夹。|Pilih satu di atas, atau pilih folder sendiri.
One step left: import it into {0}|Falta un paso: impórtalo en {0}|Noch ein Schritt: in {0} importieren|Plus qu'une étape : importe-le dans {0}|Falta um passo: importe no {0}|还差一步：导入到 {0}|Satu langkah lagi: import ke {0}
Show the file|Mostrar el archivo|Datei zeigen|Afficher le fichier|Mostrar o arquivo|显示文件|Tunjuk fail
Show the file to import|Mostrar el archivo para importar|Datei zum Importieren zeigen|Afficher le fichier à importer|Mostrar o arquivo para importar|显示要导入的文件|Tunjuk fail untuk diimport
Launchers ModHub didn't find ({0})|Launchers que ModHub no encontró ({0})|Launcher, die ModHub nicht gefunden hat ({0})|Launchers que ModHub n'a pas trouvés ({0})|Launchers que o ModHub não encontrou ({0})|ModHub 未找到的启动器（{0}）|Pelancar yang tidak ditemui ({0})
Sets everything up|Lo prepara todo|Richtet alles ein|Prépare tout|Prepara tudo|全部设置好|Menyediakan semuanya
Import once|Importar una vez|Einmal importieren|À importer une fois|Importar uma vez|导入一次|Import sekali
Adds to its mods folder|Añade a su carpeta de mods|Kommt in seinen Mods-Ordner|Ajoute à son dossier mods|Adiciona à pasta de mods|加入其模组文件夹|Tambah ke folder mod
You pick the folder|Tú eliges la carpeta|Du wählst den Ordner|Tu choisis le dossier|Você escolhe a pasta|由你选择文件夹|Anda pilih folder
Other launchers ({0})|Otros launchers ({0})|Andere Launcher ({0})|Autres launchers ({0})|Outros launchers ({0})|其他启动器（{0}）|Pelancar lain ({0})
All launchers|Todos los launchers|Alle Launcher|Tous les launchers|Todos os launchers|所有启动器|Semua pelancar
Clients|Clientes|Clients|Clients|Clientes|客户端|Klien
Launchers|Launchers|Launcher|Launchers|Launchers|启动器|Pelancar
Not in the list?|¿No está en la lista?|Nicht dabei?|Pas dans la liste ?|Não está na lista?|不在列表中？|Tiada dalam senarai?
Check that these are for Minecraft {0}|Comprueba que son para Minecraft {0}|Prüfe, ob diese für Minecraft {0} sind|Vérifie qu'ils sont pour Minecraft {0}|Confira se são para o Minecraft {0}|请确认这些适用于 Minecraft {0}|Pastikan ini untuk Minecraft {0}
Your pack gets its own instance, without OneClient's own mods. Want those too? Open the instance's settings in OneClient and turn on OneClient features.|Tu pack tendrá su propia instancia, sin los mods de OneClient. ¿También los quieres? Abre los ajustes de la instancia en OneClient y activa OneClient features.|Dein Pack bekommt eine eigene Instanz ohne OneClients Mods. Willst du die auch? Öffne in OneClient die Einstellungen der Instanz und schalte OneClient features ein.|Ton pack a sa propre instance, sans les mods de OneClient. Tu les veux aussi ? Ouvre les réglages de l'instance dans OneClient et active OneClient features.|Seu pacote ganha uma instância própria, sem os mods do OneClient. Quer eles também? Abra as configurações da instância no OneClient e ative OneClient features.|你的整合包会有独立的实例，不含 OneClient 自带的模组。也想要它们？在 OneClient 中打开该实例的设置，开启 OneClient features。|Pek anda mendapat instance sendiri, tanpa mod OneClient. Mahu juga? Buka tetapan instance dalam OneClient dan hidupkan OneClient features.
Your pack is imported without NoRisk's own mods. Want those too? Choose NoRisk Client when you import it, or later in the profile.|Tu pack se importa sin los mods de NoRisk. ¿También los quieres? Elige NoRisk Client al importarlo, o después en el perfil.|Dein Pack wird ohne NoRisks Mods importiert. Willst du die auch? Wähle NoRisk Client beim Importieren oder später im Profil.|Ton pack est importé sans les mods de NoRisk. Tu les veux aussi ? Choisis NoRisk Client à l'importation, ou plus tard dans le profil.|Seu pacote é importado sem os mods do NoRisk. Quer eles também? Escolha NoRisk Client ao importar, ou depois no perfil.|导入的整合包不含 NoRisk 自带的模组。也想要它们？导入时选择 NoRisk Client，或之后在配置中选择。|Pek anda diimport tanpa mod NoRisk. Mahu juga? Pilih NoRisk Client semasa import, atau kemudian dalam profil.
Lunar already comes with mods like Sodium, Iris and Fabric API on Fabric, so you don't need to add those.|Lunar ya incluye mods como Sodium, Iris y Fabric API en Fabric, así que no hace falta añadirlos.|Lunar bringt auf Fabric schon Mods wie Sodium, Iris und Fabric API mit, die musst du nicht hinzufügen.|Lunar inclut déjà des mods comme Sodium, Iris et Fabric API sur Fabric, inutile de les ajouter.|O Lunar já vem com mods como Sodium, Iris e Fabric API no Fabric, então não precisa adicionar.|Lunar 在 Fabric 上已自带 Sodium、Iris 和 Fabric API 等模组，无需再添加。|Lunar sudah ada mod seperti Sodium, Iris dan Fabric API pada Fabric, jadi tak perlu tambah.
Lunar already comes with {0}. If Lunar says something clashes, take yours out of the modpack.|Lunar ya incluye {0}. Si Lunar dice que algo choca, quita el tuyo del modpack.|Lunar bringt {0} schon mit. Wenn Lunar einen Konflikt meldet, nimm deine aus dem Modpack.|Lunar inclut déjà {0}. Si Lunar signale un conflit, retire le tien du modpack.|O Lunar já vem com {0}. Se o Lunar disser que algo conflita, tire o seu do modpack.|Lunar 已自带 {0}。如果 Lunar 提示冲突，请从整合包中移除你的版本。|Lunar sudah ada {0}. Jika Lunar kata ada konflik, keluarkan yang anda dari modpack.
Dawn can add performance mods like Sodium by itself. If your pack has one of them, Dawn uses yours.|Dawn puede añadir mods de rendimiento como Sodium. Si tu pack ya tiene uno, Dawn usa el tuyo.|Dawn kann Leistungs-Mods wie Sodium selbst hinzufügen. Hat dein Pack schon einen davon, nimmt Dawn deinen.|Dawn peut ajouter des mods de performance comme Sodium. Si ton pack en a déjà un, Dawn utilise le tien.|O Dawn pode adicionar mods de desempenho como o Sodium. Se o seu pacote já tiver um, o Dawn usa o seu.|Dawn 可自行添加 Sodium 等性能模组。如果你的整合包已有，Dawn 会使用你的。|Dawn boleh menambah mod prestasi seperti Sodium. Jika pek anda sudah ada, Dawn guna yang anda.
LabyMod's own features keep working next to your mods.|Las funciones de LabyMod siguen funcionando junto a tus mods.|LabyMods eigene Funktionen laufen neben deinen Mods weiter.|Les fonctions de LabyMod restent actives à côté de tes mods.|Os recursos do LabyMod continuam funcionando junto com seus mods.|LabyMod 自带功能可与你的模组同时使用。|Ciri LabyMod terus berfungsi bersama mod anda.
{0} can't run together with OptiFine. If you have OptiFine turned on in LabyMod, turn it off first.|{0} no funciona junto con OptiFine. Si tienes OptiFine activado en LabyMod, desactívalo primero.|{0} läuft nicht zusammen mit OptiFine. Ist OptiFine in LabyMod an, schalte es zuerst aus.|{0} ne fonctionne pas avec OptiFine. Si OptiFine est activé dans LabyMod, désactive-le d'abord.|{0} não funciona junto com o OptiFine. Se o OptiFine estiver ativado no LabyMod, desative primeiro.|{0} 无法与 OptiFine 同时运行。如果 LabyMod 中开启了 OptiFine，请先关闭。|{0} tak boleh jalan bersama OptiFine. Jika OptiFine dihidupkan dalam LabyMod, matikan dahulu.
These packs already have mods. If one ends up in there twice, ModHub tells you and lets you keep just one.|Estos packs ya tienen mods. Si uno queda repetido, ModHub te avisa y te deja quedarte con uno.|Diese Packs haben schon Mods. Ist einer doppelt drin, sagt ModHub Bescheid und du behältst nur einen.|Ces packs ont déjà des mods. Si l'un est en double, ModHub te prévient et tu n'en gardes qu'un.|Esses pacotes já têm mods. Se um ficar repetido, o ModHub avisa e deixa você ficar só com um.|这些整合包已有模组。如果有重复，ModHub 会提示你只保留一个。|Pek ini sudah ada mod. Jika ada yang berganda, ModHub memberitahu dan anda simpan satu sahaja.
Add a mod that isn't on Modrinth|Añade un mod que no está en Modrinth|Mod hinzufügen, der nicht auf Modrinth ist|Ajouter un mod qui n'est pas sur Modrinth|Adicionar um mod que não está no Modrinth|添加不在 Modrinth 上的模组|Tambah mod yang tiada di Modrinth
Resource packs and shaders work too. ModHub installs them along with the rest of your modpack.|También sirven packs de recursos y shaders. ModHub los instala junto con el resto de tu modpack.|Ressourcenpakete und Shader gehen auch. ModHub installiert sie mit dem Rest deines Modpacks.|Les packs de ressources et shaders marchent aussi. ModHub les installe avec le reste de ton modpack.|Pacotes de recursos e shaders também funcionam. O ModHub instala junto com o resto do seu modpack.|资源包和光影也可以。ModHub 会把它们和整合包的其余内容一起安装。|Pek sumber dan shader juga boleh. ModHub memasangnya bersama modpack anda.
Paste a link|Pega un enlace|Link einfügen|Colle un lien|Cole um link|粘贴链接|Tampal pautan
A mod's GitHub page works best: ModHub picks the right file for your Minecraft version and keeps it up to date. A link straight to a .jar or .zip file works too.|Lo mejor es la página de GitHub del mod: ModHub elige el archivo correcto para tu versión de Minecraft y lo mantiene al día. Un enlace directo a un .jar o .zip también sirve.|Am besten geht die GitHub-Seite des Mods: ModHub nimmt die richtige Datei für deine Minecraft-Version und hält sie aktuell. Ein direkter Link zu einer .jar oder .zip geht auch.|Le mieux est la page GitHub du mod : ModHub choisit le bon fichier pour ta version de Minecraft et le garde à jour. Un lien direct vers un .jar ou .zip marche aussi.|O melhor é a página do mod no GitHub: o ModHub escolhe o arquivo certo para a sua versão do Minecraft e o mantém atualizado. Um link direto para um .jar ou .zip também funciona.|最好用模组的 GitHub 页面：ModHub 会为你的 Minecraft 版本选择正确的文件并保持更新。直接指向 .jar 或 .zip 的链接也可以。|Halaman GitHub mod paling sesuai: ModHub memilih fail yang betul untuk versi Minecraft anda dan sentiasa mengemas kininya. Pautan terus ke .jar atau .zip juga boleh.
Or add the file|O añade el archivo|Oder Datei hinzufügen|Ou ajoute le fichier|Ou adicione o arquivo|或添加文件|Atau tambah fail
Is it on CurseForge or another website? Download it there, then drop it here.|¿Está en CurseForge u otra web? Descárgalo allí y suéltalo aquí.|Ist er auf CurseForge oder einer anderen Website? Lade ihn dort herunter und zieh ihn hierher.|Il est sur CurseForge ou un autre site ? Télécharge-le là-bas, puis dépose-le ici.|Está no CurseForge ou em outro site? Baixe lá e solte aqui.|在 CurseForge 或其他网站上？先在那里下载，再拖到这里。|Ada di CurseForge atau laman lain? Muat turun di sana, kemudian lepaskan di sini.
Modrinth checks its mods. Nobody checks these, so only add ones from people you trust.|Modrinth revisa sus mods. Estos no los revisa nadie, así que añade solo los de gente en quien confíes.|Modrinth prüft seine Mods. Diese prüft niemand, also nimm nur welche von Leuten, denen du vertraust.|Modrinth vérifie ses mods. Personne ne vérifie ceux-ci : n'ajoute que ceux de gens de confiance.|O Modrinth verifica os mods dele. Estes ninguém verifica, então adicione só os de quem você confia.|Modrinth 会检查其模组。这些没有人检查，只添加你信任的人的模组。|Modrinth memeriksa modnya. Yang ini tiada siapa periksa, jadi tambah hanya daripada orang yang anda percaya.
Not on Modrinth?|¿No está en Modrinth?|Nicht auf Modrinth?|Pas sur Modrinth ?|Não está no Modrinth?|不在 Modrinth 上？|Tiada di Modrinth?
Add it with a link or a file|Añádelo con un enlace o un archivo|Mit Link oder Datei hinzufügen|Ajoute-le avec un lien ou un fichier|Adicione com um link ou arquivo|用链接或文件添加|Tambah dengan pautan atau fail
, or drag the file into this window.|, o arrastra el archivo a esta ventana.|, oder zieh die Datei in dieses Fenster.|, ou glisse le fichier dans cette fenêtre.|, ou arraste o arquivo para esta janela.|，或将文件拖入此窗口。|, atau seret fail ke tetingkap ini.
Looking for the right file|Buscando el archivo correcto|Suche die richtige Datei|Recherche du bon fichier|Procurando o arquivo certo|正在查找正确的文件|Mencari fail yang betul
{0}. Kept up to date from GitHub|{0}. Se mantiene al día desde GitHub|{0}. Wird über GitHub aktuell gehalten|{0}. Gardé à jour depuis GitHub|{0}. Mantido atualizado pelo GitHub|{0}。通过 GitHub 保持更新|{0}. Dikemas kini dari GitHub
Kept up to date from GitHub|Se mantiene al día desde GitHub|Wird über GitHub aktuell gehalten|Gardé à jour depuis GitHub|Mantido atualizado pelo GitHub|通过 GitHub 保持更新|Dikemas kini dari GitHub
Nothing for Minecraft {0} yet. It gets installed once it's out|Aún no hay nada para Minecraft {0}. Se instalará cuando salga|Noch nichts für Minecraft {0}. Wird installiert, sobald es da ist|Rien pour Minecraft {0} pour l'instant. Il sera installé dès sa sortie|Ainda nada para Minecraft {0}. Será instalado quando sair|还没有 Minecraft {0} 的版本，发布后会安装|Belum ada untuk Minecraft {0}. Dipasang apabila keluar
Already in your modpack|Ya está en tu modpack|Schon in deinem Modpack|Déjà dans ton modpack|Já está no seu modpack|已在整合包中|Sudah ada dalam modpack anda
It's on GitHub too.|También está en GitHub.|Er ist auch auf GitHub.|Il est aussi sur GitHub.|Também está no GitHub.|它也在 GitHub 上。|Ia juga ada di GitHub.
Keep it up to date|Mantenerlo al día|Aktuell halten|Le garder à jour|Manter atualizado|保持更新|Sentiasa kemas kini
Keep it up to date from GitHub|Mantenerlo al día desde GitHub|Über GitHub aktuell halten|Le garder à jour depuis GitHub|Manter atualizado pelo GitHub|通过 GitHub 保持更新|Kemas kini dari GitHub
Keep up to date from there|Mantener al día desde allí|Von dort aktuell halten|Garder à jour depuis là|Manter atualizado por lá|从那里保持更新|Kemas kini dari sana
Kept up to date from GitHub from now on.|Desde ahora se mantiene al día desde GitHub.|Wird ab jetzt über GitHub aktuell gehalten.|Gardé à jour depuis GitHub à partir de maintenant.|A partir de agora, mantido atualizado pelo GitHub.|从现在起通过 GitHub 保持更新。|Mulai sekarang dikemas kini dari GitHub.
ModHub installs the newest file for the Minecraft version you play, straight from its GitHub page.|ModHub instala el archivo más nuevo para tu versión de Minecraft, directo desde su página de GitHub.|ModHub installiert die neueste Datei für deine Minecraft-Version, direkt von der GitHub-Seite.|ModHub installe le fichier le plus récent pour ta version de Minecraft, directement depuis sa page GitHub.|O ModHub instala o arquivo mais novo para a sua versão do Minecraft, direto da página do GitHub.|ModHub 直接从 GitHub 页面安装适合你的 Minecraft 版本的最新文件。|ModHub memasang fail terbaharu untuk versi Minecraft anda, terus dari halaman GitHub.
Paste its GitHub link|Pega su enlace de GitHub|GitHub-Link einfügen|Colle son lien GitHub|Cole o link do GitHub|粘贴其 GitHub 链接|Tampal pautan GitHub
Not out for {0} on GitHub yet. ModHub tells you when it is|Aún no está para {0} en GitHub. ModHub te avisa cuando salga|Auf GitHub noch nicht für {0} da. ModHub sagt dir Bescheid|Pas encore sorti pour {0} sur GitHub. ModHub te préviendra|Ainda não saiu para {0} no GitHub. O ModHub avisa quando sair|GitHub 上还没有 {0} 版本，发布后 ModHub 会告诉你|Belum keluar untuk {0} di GitHub. ModHub akan beritahu anda
Copy settings|Copiar ajustes|Einstellungen kopieren|Copier les paramètres|Copiar configurações|复制设置|Salin tetapan
Not updated yet|Aún sin actualizar|Noch nicht aktualisiert|Pas encore mis à jour|Ainda não atualizado|尚未更新|Belum dikemas kini
Not updated to {0} yet|Aún sin actualizar a {0}|Noch nicht auf {0} aktualisiert|Pas encore mis à jour pour {0}|Ainda não atualizado para {0}|尚未更新到 {0}|Belum dikemas kini ke {0}
{0} mods haven't updated to {1} yet|{0} mods aún no se han actualizado a {1}|{0} Mods sind noch nicht auf {1} aktualisiert|{0} mods ne sont pas encore à jour pour {1}|{0} mods ainda não foram atualizados para {1}|{0} 个模组尚未更新到 {1}|{0} mod belum dikemas kini ke {1}
{0} mod hasn't updated to {1} yet|{0} mod aún no se ha actualizado a {1}|{0} Mod ist noch nicht auf {1} aktualisiert|{0} mod n'est pas encore à jour pour {1}|{0} mod ainda não foi atualizado para {1}|{0} 个模组尚未更新到 {1}|{0} mod belum dikemas kini ke {1}
Their authors still have to make a version for Minecraft {0}. You don't have to do anything: ModHub looks every hour and tells you here.|Sus autores aún tienen que hacer una versión para Minecraft {0}. No tienes que hacer nada: ModHub mira cada hora y te avisa aquí.|Die Entwickler müssen noch eine Version für Minecraft {0} machen. Du musst nichts tun: ModHub schaut jede Stunde nach und sagt dir hier Bescheid.|Leurs auteurs doivent encore faire une version pour Minecraft {0}. Tu n'as rien à faire : ModHub regarde toutes les heures et te prévient ici.|Os autores ainda precisam fazer uma versão para o Minecraft {0}. Você não precisa fazer nada: o ModHub verifica a cada hora e avisa aqui.|作者还需要为 Minecraft {0} 制作新版本。你什么都不用做：ModHub 每小时检查一次，并在这里通知你。|Pembuatnya masih perlu membuat versi untuk Minecraft {0}. Anda tidak perlu buat apa-apa: ModHub menyemak setiap jam dan memberitahu anda di sini.
Is one of your mods not updated yet?|¿Uno de tus mods aún no está actualizado?|Ist einer deiner Mods noch nicht aktualisiert?|Un de tes mods n'est pas encore à jour ?|Um dos seus mods ainda não foi atualizado?|有模组还没更新？|Ada mod anda yang belum dikemas kini?
Open its page and choose|Abre su página y elige|Öffne seine Seite und wähle|Ouvre sa page et choisis|Abra a página dele e escolha|打开它的页面并选择|Buka halamannya dan pilih
Tell me when it's updated|Avísame cuando se actualice|Sag mir Bescheid, wenn er aktualisiert ist|Préviens-moi quand il est à jour|Avise-me quando atualizar|更新后通知我|Beritahu saya apabila ia dikemas kini
The people who make these mods haven't updated them to your Minecraft version yet. Choose what to do with each one. Nothing is installed until you say so.|Sus autores aún no los han actualizado a tu versión de Minecraft. Elige qué hacer con cada uno. No se instala nada hasta que lo digas.|Die Entwickler haben diese Mods noch nicht auf deine Minecraft-Version aktualisiert. Wähle, was mit jedem passieren soll. Installiert wird erst, wenn du es sagst.|Leurs auteurs ne les ont pas encore mis à jour pour ta version de Minecraft. Choisis quoi faire pour chacun. Rien n'est installé sans ton accord.|Os autores ainda não atualizaram estes mods para a sua versão do Minecraft. Escolha o que fazer com cada um. Nada é instalado até você mandar.|作者还没有把这些模组更新到你的 Minecraft 版本。请为每个模组选择处理方式。在你确认之前不会安装任何内容。|Pembuat mod ini belum mengemas kininya ke versi Minecraft anda. Pilih tindakan bagi setiap satu. Tiada apa dipasang sehingga anda setuju.`;
const I18N = (() => {
  let exact = null, pats = [];
  const at = new Map(), SKIP = ".nm,.t,.wm-h b,pre,code,.md,.pick-name,[data-no-tr],script,style,textarea";
  function set(code) {
    exact = null; pats = [];
    const col = LANG_CODES.indexOf(code);
    document.documentElement.lang = code || "en";
    if (col < 1) return;
    exact = new Map();
    LANG_ROWS.trim().split("\n").forEach(l => {
      const c = l.split("|"), en = c[0], to = c[col];
      if (!to) return;
      if (/\{\d\}/.test(en)) pats.push([new RegExp("^" + en.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\{\d\}/g, "(.+?)") + "$"), to]);
      else exact.set(en, to);
    });
  }
  function word(s) {
    if (!exact) return null;
    const k = s.trim(); if (!k || k.length > 200) return null;
    let v = exact.get(k);
    if (v == null) for (const [r, to] of pats) { const m = r.exec(k); if (m) { v = to.replace(/\{(\d)\}/g, (_, n) => m[+n + 1]); break; } }
    return v == null || v === k ? null : s.replace(k, () => v);
  }
  function visit(n) {
    if (n.nodeType === 3) {
      if (at.get && n.__tr === n.data) return;
      const p = n.parentElement; if (!p || p.closest(SKIP)) return;
      const v = word(n.data); if (v != null) { n.__tr = v; n.data = v; }
    } else if (n.nodeType === 1 && !n.closest("script,style")) {
      ["placeholder", "title", "aria-label"].forEach(a => { const s = n.getAttribute(a), v = s && !n.closest("[data-no-tr]") && word(s); if (v) n.setAttribute(a, v); });
      n.childNodes.forEach(visit);
    }
  }
  function start(code) {
    set(code); if (!exact) return;
    visit(document.body);
    new MutationObserver(l => l.forEach(m => { if (m.type === "characterData") visit(m.target); else m.addedNodes.forEach(visit); })).observe(document.body, {subtree: true, childList: true, characterData: true});
  }
  return {start, word};
})();
