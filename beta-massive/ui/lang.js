/* ---------- ModHub in more languages ----------
   One line each: English | Español | Deutsch | Français | Português | 中文 | Bahasa Melayu. {0} is a name or number.
   Anything not listed stays in English. First drafts: players who speak the language should check them. */
const LANG_CODES = ["en", "es", "de", "fr", "pt", "zh", "ms"];
const LANG_ROWS = `
Home|Inicio|Start|Accueil|Início|首页|Laman utama
Library|Biblioteca|Bibliothek|Bibliothèque|Biblioteca|库|Pustaka
Discover|Descubrir|Entdecken|Découvrir|Descobrir|发现|Terokai
Install|Instalar|Installieren|Installer|Instalar|安装|Pasang
Instances|Instancias|Instanzen|Instances|Instâncias|实例|Contoh
Ports|Adaptaciones|Portierungen|Portages|Portes|移植|Port
Settings|Ajustes|Einstellungen|Paramètres|Configurações|设置|Tetapan
Search|Buscar|Suchen|Rechercher|Pesquisar|搜索|Cari
Your packs|Tus packs|Deine Packs|Tes packs|Seus packs|你的整合包|Pek anda
How to use|Cómo usarlo|So geht's|Mode d'emploi|Como usar|使用说明|Cara guna
What's new|Novedades|Neuigkeiten|Nouveautés|Novidades|更新内容|Apa yang baharu
Give feedback|Enviar opinión|Feedback geben|Donner son avis|Enviar opinião|提供反馈|Beri maklum balas
Good morning|Buenos días|Guten Morgen|Bonjour|Bom dia|早上好|Selamat pagi
Good afternoon|Buenas tardes|Guten Tag|Bon après-midi|Boa tarde|下午好|Selamat petang
Good evening|Buenas noches|Guten Abend|Bonsoir|Boa noite|晚上好|Selamat malam
Up late?|¿Aún despierto?|Noch wach?|Encore debout ?|Acordado até tarde?|还没睡？|Belum tidur?
Here's what's going on with your mods.|Esto es lo que pasa con tus mods.|Das ist bei deinen Mods los.|Voici où en sont tes mods.|Veja o que há com seus mods.|看看你的模组有什么动态。|Inilah perkembangan mod anda.
Share a modpack|Compartir un modpack|Modpack teilen|Partager un modpack|Compartilhar um modpack|分享整合包|Kongsi pek mod
Mod updates|Actualizaciones de mods|Mod-Updates|Mises à jour des mods|Atualizações de mods|模组更新|Kemas kini mod
Everything's up to date.|Todo está al día.|Alles ist aktuell.|Tout est à jour.|Tudo está atualizado.|全部都是最新的。|Semuanya terkini.
Check now|Comprobar ahora|Jetzt prüfen|Vérifier|Verificar agora|立即检查|Semak sekarang
Check again|Comprobar otra vez|Erneut prüfen|Vérifier à nouveau|Verificar de novo|再次检查|Semak semula
Update all|Actualizar todo|Alle aktualisieren|Tout mettre à jour|Atualizar tudo|全部更新|Kemas kini semua
See what's new|Ver novedades|Neuigkeiten ansehen|Voir les nouveautés|Ver novidades|查看更新内容|Lihat apa yang baharu
Your instances|Tus instancias|Deine Instanzen|Tes instances|Suas instâncias|你的实例|Contoh anda
See all|Ver todas|Alle ansehen|Tout voir|Ver todas|查看全部|Lihat semua
Nothing installed yet.|Aún no hay nada instalado.|Noch nichts installiert.|Rien d'installé pour l'instant.|Nada instalado ainda.|还没有安装任何内容。|Belum ada yang dipasang.
Nothing installed yet|Aún no hay nada instalado|Noch nichts installiert|Rien d'installé pour l'instant|Nada instalado ainda|还没有安装任何内容|Belum ada yang dipasang
Install my mods|Instalar mis mods|Meine Mods installieren|Installer mes mods|Instalar meus mods|安装我的模组|Pasang mod saya
Recent fixes|Arreglos recientes|Letzte Reparaturen|Corrections récentes|Correções recentes|最近的修复|Pembaikan terkini
Problems ModHub sorted out for you|Problemas que ModHub resolvió por ti|Probleme, die ModHub für dich gelöst hat|Problèmes réglés par ModHub|Problemas que o ModHub resolveu para você|ModHub 已为你解决的问题|Masalah yang ModHub selesaikan untuk anda
New this week|Nuevo esta semana|Neu diese Woche|Nouveau cette semaine|Novo esta semana|本周新增|Baharu minggu ini
Just updated|Recién actualizados|Gerade aktualisiert|Mis à jour récemment|Atualizados agora|刚刚更新|Baru dikemas kini
What's new this week|Novedades de esta semana|Das ist neu diese Woche|Les nouveautés de la semaine|Novidades desta semana|本周动态|Apa yang baharu minggu ini
Welcome back|Hola de nuevo|Willkommen zurück|Content de te revoir|Bem-vindo de volta|欢迎回来|Selamat kembali
The mods, packs and shaders you always play with.|Los mods, packs y shaders con los que siempre juegas.|Die Mods, Packs und Shader, mit denen du immer spielst.|Les mods, packs et shaders avec lesquels tu joues.|Os mods, pacotes e shaders que você sempre usa.|你常用的模组、资源包和光影。|Mod, pek dan shader yang selalu anda guna.
Share|Compartir|Teilen|Partager|Compartilhar|分享|Kongsi
Import from a launcher|Importar de un launcher|Aus einem Launcher importieren|Importer d'un launcher|Importar de um launcher|从启动器导入|Import dari pelancar
+ New loadout|+ Nuevo conjunto|+ Neues Loadout|+ Nouvel ensemble|+ Novo conjunto|+ 新建配置|+ Set baharu
New loadout|Nuevo conjunto|Neues Loadout|Nouvel ensemble|Novo conjunto|新建配置|Set baharu
Mods|Mods|Mods|Mods|Mods|模组|Mod
Resource packs|Paquetes de recursos|Ressourcenpakete|Packs de ressources|Pacotes de recursos|资源包|Pek sumber
Shaders|Shaders|Shader|Shaders|Shaders|光影|Shader
Performance boost|Más rendimiento|Mehr Leistung|Plus de performances|Mais desempenho|性能提升|Tingkatkan prestasi
Any loader|Cualquier loader|Jeder Loader|Tous les loaders|Qualquer loader|任意加载器|Mana-mana loader
Add|Añadir|Hinzufügen|Ajouter|Adicionar|添加|Tambah
In library|En la biblioteca|In der Bibliothek|Dans la bibliothèque|Na biblioteca|已在库中|Dalam pustaka
Remove|Quitar|Entfernen|Retirer|Remover|移除|Buang
What's popular for your version, plus picks that suit your mods.|Lo más popular para tu versión, y sugerencias para tus mods.|Beliebtes für deine Version und Tipps, die zu deinen Mods passen.|Ce qui marche pour ta version, et des idées pour tes mods.|O que é popular na sua versão, e sugestões para seus mods.|适合你版本的热门内容，以及为你推荐的模组。|Yang popular untuk versi anda, serta cadangan yang sesuai.
Pick a version and a launcher. ModHub does the rest.|Elige una versión y un launcher. ModHub hace el resto.|Wähle Version und Launcher. ModHub macht den Rest.|Choisis une version et un launcher. ModHub fait le reste.|Escolha uma versão e um launcher. O ModHub faz o resto.|选择版本和启动器，其余交给 ModHub。|Pilih versi dan pelancar. ModHub uruskan selebihnya.
Minecraft version|Versión de Minecraft|Minecraft-Version|Version de Minecraft|Versão do Minecraft|Minecraft 版本|Versi Minecraft
Loadout|Conjunto|Loadout|Ensemble|Conjunto|配置|Set
Where should your mods go?|¿Dónde van tus mods?|Wohin sollen deine Mods?|Où installer tes mods ?|Para onde vão seus mods?|模组安装到哪里？|Di mana mod anda patut dipasang?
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
Installed|Instalado|Installiert|Installé|Instalado|已安装|Dipasang
Ready|Listo|Bereit|Prêt|Pronto|就绪|Sedia
Not out yet|Aún no ha salido|Noch nicht erschienen|Pas encore sorti|Ainda não saiu|尚未发布|Belum keluar
Needs you|Te necesita|Braucht dich|À toi de jouer|Precisa de você|需要你处理|Perlukan anda
Skipped|Omitido|Übersprungen|Ignoré|Ignorado|已跳过|Dilangkau
Everything ModHub has installed, ready to update.|Todo lo que ModHub ha instalado, listo para actualizar.|Alles, was ModHub installiert hat, bereit zum Aktualisieren.|Tout ce que ModHub a installé, prêt à être mis à jour.|Tudo que o ModHub instalou, pronto para atualizar.|ModHub 安装的全部内容，随时可更新。|Semua yang ModHub pasang, sedia dikemas kini.
Sync settings|Sincronizar ajustes|Einstellungen abgleichen|Synchroniser les réglages|Sincronizar configurações|同步设置|Segerak tetapan
Update|Actualizar|Aktualisieren|Mettre à jour|Atualizar|更新|Kemas kini
Check for problems|Buscar problemas|Auf Probleme prüfen|Chercher les problèmes|Verificar problemas|检查问题|Semak masalah
What changed|Qué ha cambiado|Was sich geändert hat|Ce qui a changé|O que mudou|更改内容|Apa yang berubah
Tools|Herramientas|Werkzeuge|Outils|Ferramentas|工具|Alat
Remove from list|Quitar de la lista|Aus der Liste entfernen|Retirer de la liste|Remover da lista|从列表移除|Buang dari senarai
Build a fresh pack|Crear un pack nuevo|Neues Pack erstellen|Créer un nouveau pack|Criar um novo pacote|重新构建整合包|Bina pek baharu
Why is this here?|¿Por qué está aquí?|Warum ist das hier?|Pourquoi c'est là ?|Por que isto está aqui?|为什么有这个？|Kenapa ini ada?
Time machine|Máquina del tiempo|Zeitmaschine|Machine à remonter le temps|Máquina do tempo|时光机|Mesin masa
Mod settings|Ajustes de los mods|Mod-Einstellungen|Réglages des mods|Configurações dos mods|模组设置|Tetapan mod
Close|Cerrar|Schließen|Fermer|Fechar|关闭|Tutup
Cancel|Cancelar|Abbrechen|Annuler|Cancelar|取消|Batal
Save|Guardar|Speichern|Enregistrer|Salvar|保存|Simpan
Not now|Ahora no|Nicht jetzt|Pas maintenant|Agora não|以后再说|Bukan sekarang
Try again|Reintentar|Erneut versuchen|Réessayer|Tentar de novo|重试|Cuba lagi
Continue|Continuar|Weiter|Continuer|Continuar|继续|Teruskan
Stop|Detener|Stopp|Arrêter|Parar|停止|Henti
Make ModHub look and work the way you like.|Haz que ModHub sea como tú quieras.|Mach ModHub so, wie du es magst.|Adapte ModHub à tes goûts.|Deixe o ModHub do seu jeito.|把 ModHub 调成你喜欢的样子。|Ubah ModHub mengikut citarasa anda.
Appearance|Apariencia|Aussehen|Apparence|Aparência|外观|Penampilan
Pick a theme. Open More options to fine-tune it.|Elige un tema. Abre Más opciones para ajustarlo.|Wähle ein Design. Unter Weitere Optionen geht es genauer.|Choisis un thème. Ouvre Plus d'options pour l'ajuster.|Escolha um tema. Abra Mais opções para ajustar.|选择主题，在“更多选项”中微调。|Pilih tema. Buka Lagi pilihan untuk melaras.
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
Check for updates|Buscar actualizaciones|Nach Updates suchen|Rechercher des mises à jour|Procurar atualizações|检查更新|Semak kemas kini
Update now|Actualizar ahora|Jetzt aktualisieren|Mettre à jour|Atualizar agora|立即更新|Kemas kini sekarang
Storage|Almacenamiento|Speicher|Stockage|Armazenamento|存储|Storan
See what takes up space, and clear out what you don't need.|Mira qué ocupa espacio y borra lo que no necesites.|Sieh, was Platz braucht, und räume auf.|Vois ce qui prend de la place et fais le tri.|Veja o que ocupa espaço e limpe o que não precisa.|查看占用空间的内容，清理不需要的部分。|Lihat apa yang guna ruang, dan buang yang tidak perlu.
See what's using space|Ver qué ocupa espacio|Speicherplatz ansehen|Voir l'espace utilisé|Ver o que ocupa espaço|查看空间占用|Lihat penggunaan ruang
Your library|Tu biblioteca|Deine Bibliothek|Ta bibliothèque|Sua biblioteca|你的库|Pustaka anda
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
Install your mods once and ModHub keeps an eye on updates for them here.|Instala tus mods una vez y ModHub vigilará aquí sus actualizaciones.|Installiere deine Mods einmal, dann behält ModHub hier ihre Updates im Blick.|Installe tes mods une fois et ModHub surveillera leurs mises à jour ici.|Instale seus mods uma vez e o ModHub acompanha as atualizações aqui.|安装一次模组后，ModHub 会在这里留意它们的更新。|Pasang mod anda sekali dan ModHub akan memantau kemas kininya di sini.
Nothing's needed fixing lately. ModHub checks your mods whenever they change.|Últimamente no hubo nada que arreglar. ModHub revisa tus mods cada vez que cambian.|Zuletzt gab es nichts zu reparieren. ModHub prüft deine Mods bei jeder Änderung.|Rien à réparer récemment. ModHub vérifie tes mods à chaque changement.|Nada precisou de conserto ultimamente. O ModHub verifica seus mods sempre que eles mudam.|最近没有需要修复的问题。模组有变动时 ModHub 都会检查。|Tiada apa perlu dibaiki baru-baru ini. ModHub menyemak mod anda setiap kali ia berubah.
Waiting for a mod?|¿Esperas un mod?|Wartest du auf einen Mod?|Tu attends un mod ?|Esperando um mod?|在等某个模组？|Menunggu sesuatu mod?
If one isn't out for your version yet, open its page and choose|Si aún no está para tu versión, abre su página y elige|Wenn es ihn für deine Version noch nicht gibt, öffne seine Seite und wähle|S'il n'est pas encore sorti pour ta version, ouvre sa page et choisis|Se ainda não saiu para a sua versão, abra a página dele e escolha|如果它还没有支持你的版本，打开它的页面并选择|Jika ia belum keluar untuk versi anda, buka halamannya dan pilih
Tell me when it's out|Avísame cuando salga|Sag mir Bescheid, wenn er da ist|Préviens-moi à sa sortie|Avise-me quando sair|发布时通知我|Beritahu saya apabila ia keluar
For Minecraft {0} with {1}|Para Minecraft {0} con {1}|Für Minecraft {0} mit {1}|Pour Minecraft {0} avec {1}|Para Minecraft {0} com {1}|适用于 Minecraft {0}（{1}）|Untuk Minecraft {0} dengan {1}
Worth a look|Merece la pena|Einen Blick wert|À découvrir|Vale a pena ver|值得一看|Patut dilihat
Popular with ModHub players|Populares entre jugadores de ModHub|Beliebt bei ModHub-Spielern|Populaires chez les joueurs ModHub|Populares entre jogadores do ModHub|ModHub 玩家喜爱|Popular dalam kalangan pemain ModHub
For Minecraft|Para Minecraft|Für Minecraft|Pour Minecraft|Para Minecraft|适用于 Minecraft|Untuk Minecraft
{0} downloads|{0} descargas|{0} Downloads|{0} téléchargements|{0} downloads|{0} 次下载|{0} muat turun
Your mods ({0})|Tus mods ({0})|Deine Mods ({0})|Tes mods ({0})|Seus mods ({0})|你的模组（{0}）|Mod anda ({0})
Found it on CurseForge?|¿Lo encontraste en CurseForge?|Auf CurseForge gefunden?|Trouvé sur CurseForge ?|Encontrou no CurseForge?|在 CurseForge 上找到的？|Jumpa di CurseForge?
Add from CurseForge|Añadir desde CurseForge|Von CurseForge hinzufügen|Ajouter depuis CurseForge|Adicionar do CurseForge|从 CurseForge 添加|Tambah dari CurseForge
Adds a new profile with its own mods folder. Fabric and Quilt are fully automatic. Forge/NeoForge need the loader installed once.|Añade un perfil nuevo con su propia carpeta de mods. Fabric y Quilt son automáticos. Forge/NeoForge necesitan el loader instalado una vez.|Legt ein neues Profil mit eigenem Mods-Ordner an. Fabric und Quilt laufen automatisch. Bei Forge/NeoForge muss der Loader einmal installiert sein.|Ajoute un profil avec son propre dossier de mods. Fabric et Quilt sont automatiques. Forge/NeoForge demandent d'installer le loader une fois.|Cria um perfil novo com sua própria pasta de mods. Fabric e Quilt são automáticos. Forge/NeoForge precisam do loader instalado uma vez.|新建一个带独立模组文件夹的配置。Fabric 和 Quilt 全自动；Forge/NeoForge 需先安装一次加载器。|Menambah profil baharu dengan folder mod sendiri. Fabric dan Quilt automatik sepenuhnya. Forge/NeoForge perlukan loader dipasang sekali.
Copies mods into any mods folder. Works with every launcher.|Copia los mods en cualquier carpeta. Sirve con todos los launchers.|Kopiert Mods in jeden Mods-Ordner. Geht mit jedem Launcher.|Copie les mods dans n'importe quel dossier. Marche avec tous les launchers.|Copia os mods para qualquer pasta. Funciona com todos os launchers.|把模组复制到任意文件夹，适用于所有启动器。|Menyalin mod ke mana-mana folder. Berfungsi dengan semua pelancar.
Any launcher or folder|Cualquier launcher o carpeta|Beliebiger Launcher oder Ordner|N'importe quel launcher ou dossier|Qualquer launcher ou pasta|任意启动器或文件夹|Mana-mana pelancar atau folder
Make more loadouts in Library, like PvP or Building.|Crea más conjuntos en Biblioteca, como PvP o Construcción.|Lege in der Bibliothek weitere Loadouts an, etwa PvP oder Bauen.|Crée d'autres loadouts dans Bibliothèque, comme PvP ou Construction.|Crie mais conjuntos na Biblioteca, como PvP ou Construção.|可在“库”中新建更多配置，例如 PvP 或建筑。|Buat lagi loadout di Pustaka, seperti PvP atau Pembinaan.
No ports yet|Aún no hay adaptaciones|Noch keine Portierungen|Pas encore de portage|Nenhum porte ainda|还没有移植|Belum ada port
ModHub checks for updates every few hours.|ModHub busca actualizaciones cada pocas horas.|ModHub sucht alle paar Stunden nach Updates.|ModHub cherche des mises à jour toutes les quelques heures.|O ModHub procura atualizações a cada poucas horas.|ModHub 每隔几小时检查一次更新。|ModHub menyemak kemas kini setiap beberapa jam.
ModHub finds these on its own. Change them only if you moved a launcher.|ModHub las encuentra solo. Cámbialas solo si moviste un launcher.|ModHub findet sie selbst. Ändere sie nur, wenn du einen Launcher verschoben hast.|ModHub les trouve tout seul. Change-les seulement si tu as déplacé un launcher.|O ModHub encontra sozinho. Mude só se você moveu um launcher.|ModHub 会自动找到这些文件夹。只有移动过启动器才需要更改。|ModHub mencarinya sendiri. Ubah hanya jika anda memindahkan pelancar.
ModHub keeps running in the background until you stop it.|ModHub sigue en segundo plano hasta que lo cierres.|ModHub läuft im Hintergrund weiter, bis du es beendest.|ModHub continue en arrière-plan jusqu'à ce que tu le quittes.|O ModHub continua em segundo plano até você encerrar.|ModHub 会在后台运行，直到你停止它。|ModHub terus berjalan di latar belakang sehingga anda menghentikannya.
Uninstall ModHub and everything it added. Your Minecraft instances and mods stay.|Desinstala ModHub y todo lo que añadió. Tus instancias y mods se quedan.|Entfernt ModHub und alles, was es angelegt hat. Deine Instanzen und Mods bleiben.|Désinstalle ModHub et tout ce qu'il a ajouté. Tes instances et mods restent.|Desinstala o ModHub e tudo que ele criou. Suas instâncias e mods ficam.|卸载 ModHub 及其添加的内容。你的 Minecraft 实例和模组会保留。|Nyahpasang ModHub dan semua yang ditambahnya. Instance dan mod Minecraft anda kekal.
Back to top|Volver arriba|Nach oben|Haut de page|Voltar ao topo|回到顶部|Kembali ke atas
This translation is a first draft, and longer texts are still in English. Spotted a mistake? Give feedback from the sidebar.|Esta traducción es un primer borrador y los textos largos siguen en inglés. ¿Viste un error? Envía tu opinión desde el menú.|Diese Übersetzung ist ein erster Entwurf, längere Texte sind noch auf Englisch. Fehler gefunden? Gib Feedback über die Seitenleiste.|Cette traduction est une première version, et les textes longs sont encore en anglais. Une erreur ? Donne ton avis depuis le menu.|Esta tradução é um primeiro rascunho, e textos longos ainda estão em inglês. Viu um erro? Envie sua opinião pelo menu.|这是翻译初稿，较长的文字仍为英文。发现错误？请从侧边栏提供反馈。|Terjemahan ini draf pertama, dan teks panjang masih dalam bahasa Inggeris. Jumpa kesilapan? Beri maklum balas dari bar sisi.
These aren't out for your version yet. Choose what to do with each one. Nothing is installed until you say so.|Estos aún no están para tu versión. Elige qué hacer con cada uno. No se instala nada hasta que lo digas.|Diese gibt es für deine Version noch nicht. Wähle, was mit jedem passieren soll. Installiert wird erst, wenn du es sagst.|Ceux-ci ne sont pas encore sortis pour ta version. Choisis quoi faire pour chacun. Rien n'est installé sans ton accord.|Estes ainda não saíram para a sua versão. Escolha o que fazer com cada um. Nada é instalado até você mandar.|这些模组还不支持你的版本。请为每个模组选择处理方式。在你确认之前不会安装任何内容。|Ini belum keluar untuk versi anda. Pilih tindakan bagi setiap satu. Tiada apa dipasang sehingga anda setuju.
Not out for {0} yet|Aún no está para {0}|Noch nicht für {0} erschienen|Pas encore sorti pour {0}|Ainda não saiu para {0}|尚未支持 {0}|Belum keluar untuk {0}
Changes save right away. Reset brings back how it was before ModHub.|Los cambios se guardan al momento. Restablecer lo deja como antes de ModHub.|Änderungen werden sofort gespeichert. Zurücksetzen stellt den Stand vor ModHub wieder her.|Les changements sont enregistrés aussitôt. Réinitialiser remet tout comme avant ModHub.|As mudanças são salvas na hora. Redefinir volta ao que era antes do ModHub.|更改会立即保存。重置会恢复到 ModHub 修改之前的样子。|Perubahan disimpan serta-merta. Tetapkan semula mengembalikan keadaan sebelum ModHub.
Search {0} settings|Buscar en {0} ajustes|{0} Einstellungen durchsuchen|Rechercher dans {0} paramètres|Pesquisar {0} configurações|搜索 {0} 项设置|Cari {0} tetapan`;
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
