"""Локализация: русский и английский."""
from game.data import TYPES

LANG = ["ru"]

S = {
    "title": ("Морская баталия", "Naval Battle"),
    "subtitle": ("игра в кораблики по книге О. Орлова", "the ship game from O. Orlov's book"),
    "play_ai": ("Играть с компьютером", "Play vs computer"),
    "play_net": ("Игра по сети", "Network game"),
    "play_lan": ("Игра в локальной сети", "Play on LAN"),
    "editor": ("Редактор карт", "Map editor"),
    "rules": ("Правила", "Rules"),
    "language": ("Язык: Русский", "Language: English"),
    "quit": ("Выход", "Quit"),
    "back": ("Назад", "Back"),
    "start": ("Начать", "Start"),
    "map": ("Карта", "Map"),
    "map_random": ("Случайная", "Random"),
    "map_file": ("Из файла", "From file"),
    "size": ("Размер поля", "Board size"),
    "seed": ("Зерно (пусто — случайно)", "Seed (empty = random)"),
    "your_side": ("Ваш флот", "Your fleet"),
    "side0": ("Жёлтые", "Yellow"),
    "side1": ("Зелёные", "Green"),
    "side0_gen": ("жёлтых", "Yellow"),
    "red": ("Красные", "Red"),
    "red_gen": ("красных", "Red"),
    "blue": ("Синие", "Blue"),
    "blue_gen": ("синих", "Blue"),
    "fleet_west": ("Красные — слева", "Red — on the left"),
    "fleet_east": ("Красные — справа", "Red — on the right"),
    "side1_gen": ("зелёных", "Green"),
    "your_name": ("Ваше имя", "Your name"),
    "server": ("Сервер (адрес:порт)", "Server (host:port)"),
    "connect": ("Подключиться", "Connect"),
    "connecting": ("Подключение…", "Connecting…"),
    "rooms": ("Комнаты на сервере", "Rooms on server"),
    "no_rooms": ("Пока нет комнат — создайте свою", "No rooms yet — create one"),
    "refresh": ("Обновить", "Refresh"),
    "create_room": ("Создать комнату", "Create room"),
    "join": ("Войти", "Join"),
    "room_name": ("Название комнаты", "Room name"),
    "waiting_opp": ("Ожидание соперника…", "Waiting for opponent…"),
    "lan_host": ("Создать игру", "Host game"),
    "lan_find": ("Игры в сети", "Games on network"),
    "lan_none": ("Игр не найдено. Можно ввести IP вручную.", "No games found. You can enter an IP manually."),
    "lan_ip": ("IP хоста", "Host IP"),
    "lan_your_ip": ("Ваш адрес в сети: {ip}:{port}", "Your LAN address: {ip}:{port}"),
    "players": ("Игроки", "Players"),
    "started": ("идёт игра", "in progress"),
    "disconnected": ("Соединение потеряно", "Connection lost"),
    "opponent_left": ("Соперник отключился. Подождите — он может переподключиться.", "Opponent disconnected. Wait — they may reconnect."),
    "opponent_back": ("Соперник вернулся", "Opponent is back"),
    "reconnect": ("Переподключиться", "Reconnect"),
    "menu": ("В меню", "Menu"),
    # игра
    "turn_of": ("Ход {side}", "{side} to move"),
    "your_turn": ("Ваш ход", "Your turn"),
    "opp_turn": ("Ход соперника", "Opponent's turn"),
    "turn_n": ("Ход №{n}", "Turn {n}"),
    "spin_hint": ("Щёлкните по вертушке, чтобы узнать ветер. Потом выберите корабль и клетку для хода",
                  "Flick the spinner to get the wind, then pick a ship and a cell to move to"),
    "why_moved": ("Этот корабль уже ходил в этот ход", "This ship has already moved this turn"),
    "why_busy": ("Корабль на ремонте", "The ship is under repair"),
    "why_storm": ("Буря: своим ходом корабли не ходят. В гавани корабли стоят на месте", "Storm: no ship moves under its own power; ships in harbour stay put"),
    "why_calm": ("Штиль: парусник стоит. Ходят только корабли с вёслами или паром", "Calm: sailing ships stay put; only oared and steam ships move"),
    "why_shot_port": ("Выстрелив из порта, корабль уходит с клетки только в следующий ход", "Having fired from port, the ship may leave only next turn"),
    "why_blocked": ("Этому кораблю по ветру некуда идти: путь закрыт или ветер встречный", "No way for this ship with this wind: path blocked or headwind"),
    "fire_hint": ("Щёлкните по стрелке вертушки — выстрел!", "Flick the spinner arrow to fire!"),
    "wind": ("Ветер", "Wind"),
    "wind_none": ("ещё не крутили", "not spun yet"),
    "fresh": ("свежий ветер", "fresh wind"),
    "calm": ("штиль", "calm"),
    "storm": ("буря", "storm"),
    "dir": (["С", "СВ", "В", "ЮВ", "Ю", "ЮЗ", "З", "СЗ"], ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]),
    "end_turn": ("Конец хода", "End turn"),
    "salvo": ("Залп", "Salvo"),
    "salvo_on": ("Залп: выберите корабли и цель", "Salvo: pick ships, then target"),
    "repair": ("Ремонт", "Repair"),
    "repair_fort": ("Чинить форт", "Repair fort"),
    "stop_repair": ("Прекратить ремонт", "Stop repair"),
    "surrender": ("Сдаться", "Surrender"),
    "surrender_q": ("Точно сдаться? Нажмите ещё раз.", "Really surrender? Click again."),
    "cancel": ("Отмена", "Cancel"),
    "holes": ("Пробоины", "Holes"),
    "shots": ("Выстрелов", "Shots"),
    "range": ("Дальность", "Range"),
    "speed": ("Ход: ветер / штиль / буря", "Move: wind / calm / storm"),
    "guns": ("пушек", "guns"),
    "fort1": ("Форт I линии", "1st line fort"),
    "fort2": ("Форт II линии", "2nd line fort"),
    "fort_ruined": ("разрушен", "destroyed"),
    "docked": ("в доке, осталось ходов: {n}", "in dock, turns left: {n}"),
    "crew": ("чинит форт", "repairing fort"),
    "moved": ("уже ходил", "moved"),
    "shot_done": ("уже стрелял", "fired"),
    "repair_any_port": ("починится в любом своём порту", "can repair in any own port"),
    "royal_port": ("Королевский порт", "Royal port"),
    "royal_hold": ("Королевский порт {side}: захват {n}/3", "{side} royal port: capture {n}/3"),
    "log": ("Журнал", "Log"),
    "chat_hint": ("Enter — сообщение сопернику", "Enter — message to opponent"),
    "win_royal": ("Победа {side}! Королевский порт захвачен.", "Victory for {side}! The royal port is captured."),
    "win_fleet": ("Победа {side}! Флот противника уничтожен.", "Victory for {side}! The enemy fleet is destroyed."),
    "win_surrender": ("Победа {side}! Противник сдался.", "Victory for {side}! The enemy surrendered."),
    "you_win": ("Вы победили!", "You win!"),
    "you_lose": ("Вы проиграли.", "You lose."),
    "hit": ("Попадание!", "Hit!"),
    "miss": ("Промах", "Miss"),
    "multi": ("Несколько", "Multi-select"),
    "help_touch": ("Касание — выбрать/ходить/стрелять · Палец — двигать карту · Два пальца — масштаб",
                   "Tap select/move/fire · Drag to pan · Pinch to zoom"),
    "ed_help_touch": ("Палец — рисовать · Два пальца — двигать и масштабировать карту",
                      "Finger paints · Two fingers pan and zoom"),
    "help_keys": ("ЛКМ — выбрать корабль или цель · ПКМ — ход в клетку · Shift — несколько · тащить ЛКМ/СКМ, колесо — карта · Пробел — вертушка",
                  "LMB select ship or target · RMB move to cell · Shift multi · drag LMB/MMB, wheel map · Space spinner"),
    "move_rmb_hint": ("Ход — правой кнопкой мыши по подсвеченной клетке", "Move with the right mouse button on a highlighted cell"),
    "move_pick_ship": ("Сначала выберите один свой корабль левой кнопкой", "First select one of your ships with the left button"),
    # события
    "ev_wind": ("{side}: {strength} на {dir}", "{side}: {strength} toward {dir}"),
    "ev_move": ("{ship} — на {to}", "{ship} — to {to}"),
    "ev_port_repair": ("«{ship}» чинится в порту: осталось пробоин {n}", "{ship} repairs in port: {n} holes left"),
    "ev_shore_hit": ("Буря ударила «{ship}» о берег: пробоина!", "The storm threw {ship} onto the shore: a hole!"),
    "repairing_here": ("чинится здесь: −1 пробоина за ход без хода и выстрела", "repairs here: −1 hole per turn if it neither moves nor fires"),
    "hit_short": ("попадание", "hit"),
    "battle_status": ("Ход сражения", "Battle status"),
    "close": ("Закрыть", "Close"),
    "you": ("вы", "you"),
    "computer": ("компьютер", "computer"),
    "opponent": ("соперник", "opponent"),
    "st_summary": ("На плаву: {a} · Потоплено: {s} · Целых фортов: {f} из 6", "Afloat: {a} · Sunk: {s} · Forts standing: {f} of 6"),
    "st_royal_threat": ("Королевский порт под угрозой: {n}/3", "Royal port threatened: {n}/3"),
    "st_sunk_header": ("Потоплены", "Sunk"),
    "st_sunk": ("потоплен", "sunk"),
    "st_crew": ("чинит форт №{n}", "repairing fort #{n}"),
    "st_royal": ("штурмует Королевский порт", "storming the royal port"),
    "st_repairing": ("чинится в порту №{n}", "repairing in port #{n}"),
    "st_in_port": ("в порту №{n}", "in port #{n}"),
    "st_damaged": ("повреждён, в море", "damaged, at sea"),
    "st_at_sea": ("в море", "at sea"),
    "net_host_btn": ("Создать игру", "Host a game"),
    "net_host_title": ("Создать игру", "Host a game"),
    "net_host_text": ("Вы — хозяин игры: она запустится на этом компьютере, а соперник подключится к вам.",
                      "You host the game on this computer; your opponent connects to you."),
    "net_host_step1": ("Нажмите «Создать игру», выберите карту и свой флот.", "Click “Host a game”, pick a map and your fleet."),
    "net_host_step2": ("На экране появится адрес — скажите его сопернику.", "Your address appears on screen — tell it to your opponent."),
    "net_host_step3": ("Если Windows спросит про доступ к сети — нажмите «Разрешить».",
                       "If Windows asks about network access, click “Allow”."),
    "net_join_title": ("Подключиться к игре", "Join a game"),
    "join_addr_label": ("…или введите адрес хозяина игры", "…or type the host’s address"),
    "addr_placeholder": ("например 192.168.1.5", "e.g. 192.168.1.5"),
    "lan_searching": ("Ищем игры в вашей сети (Wi‑Fi, роутер)… Если соперник уже создал игру, она появится здесь — дважды щёлкните по ней.",
                      "Looking for games on your network… If your opponent has hosted one, it will appear here — double-click it."),
    "net_join_hint": ("Адрес показан у соперника на экране после «Создать игру». Через интернет к нему можно подключиться, только если его роутер пропускает порт 5577 (иначе используйте сервер с комнатами).",
                      "The address is shown on the host’s screen. Over the internet it works only if the host’s router forwards port 5577 (otherwise use a rooms server)."),
    "rooms_server_btn": ("Сервер с комнатами (для опытных)…", "Rooms server (advanced)…"),
    "rooms_server_title": ("Сервер с комнатами", "Rooms server"),
    "rooms_server_help": ("Сервер — отдельная программа: меню «Пуск» → «Морская баталия» → «Сервер для игры по сети» (или python -m net.server). Удобно поставить его на компьютер с внешним адресом: тогда оба игрока подключаются к нему, создают комнату и входят в неё.",
                          "The server is a separate program: Start menu → Naval Battle → Network game server (or python -m net.server). Put it on a machine with a public address; both players connect to it, one creates a room, the other joins."),
    "connecting_to": ("Подключаемся к {addr}…", "Connecting to {addr}…"),
    "connected_to": ("Подключено к {addr}", "Connected to {addr}"),
    "conn_err_name": ("Адрес «{addr}» не найден. Проверьте, нет ли опечатки.", "Address “{addr}” not found. Check for typos."),
    "conn_err_refused": ("По адресу {addr} никто не ждёт игры. Проверьте адрес и то, что соперник уже нажал «Создать игру».",
                         "Nobody is hosting at {addr}. Check the address and that your opponent has clicked “Host a game”."),
    "conn_err_timeout": ("Нет ответа от {addr}. Адрес неверный, компьютер соперника выключен или порт 5577 закрыт брандмауэром/роутером.",
                         "No answer from {addr}: wrong address, the host is off, or port 5577 is blocked by a firewall/router."),
    "conn_err_other": ("Не удалось подключиться к {addr}: {e}", "Could not connect to {addr}: {e}"),
    "host_port_busy": ("Порт {port} уже занят: возможно, игра уже создана в другом окне или запущен сервер.",
                       "Port {port} is busy: a game may already be hosted in another window or a server is running."),
    "addr_bad": ("Не понял адрес. Пример: 192.168.1.5 или 192.168.1.5:5577", "Can't read the address. Example: 192.168.1.5 or 192.168.1.5:5577"),
    "join_need_addr": ("Выберите игру в списке или введите адрес хозяина игры.", "Pick a game in the list or type the host’s address."),
    "joining": ("Подключено. Входим в игру…", "Connected. Joining the game…"),
    "err_game_started": ("Эта игра уже идёт: к ней подключился другой игрок.", "This game is already in progress with another player."),
    "err_no_game_yet": ("Хозяин ещё не выбрал карту. Подождите и попробуйте снова.", "The host hasn't picked a map yet. Wait and try again."),
    "need_connect": ("Сначала подключитесь к серверу.", "Connect to the server first."),
    "pick_room": ("Выберите комнату в списке.", "Pick a room in the list."),
    "room_free": ("ждёт соперника", "waiting for opponent"),
    "room_full": ("занята", "full"),
    "err_version": ("У вас и у сервера разные версии игры. Обновите игру у обоих игроков.", "Your game and the server have different versions. Update the game for both players."),
    "wait_title": ("Ждём соперника", "Waiting for your opponent"),
    "wait_lan": ("Соперник в той же сети (Wi‑Fi, роутер): пусть откроет «Игра по сети» — ваша игра появится у него в списке. Или пусть введёт адрес:",
                 "Opponent on the same network: let them open “Network game” — your game appears in their list. Or they type:"),
    "wait_net": ("Соперник через интернет: адрес {ip}:{port}. Для этого роутер должен пропускать порт {port} на этот компьютер.",
                 "Opponent over the internet: address {ip}:{port}. Your router must forward port {port} to this computer."),
    "wait_net_unknown": ("Для игры через интернет нужен внешний адрес и проброс порта {port} на роутере — или сервер с комнатами.",
                         "For internet play you need your public address and port {port} forwarded on the router — or a rooms server."),
    "wait_room": ("Комната «{name}» на сервере {addr}. Сопернику: «Игра по сети» → «Сервер с комнатами» → этот адрес → войти в комнату.",
                  "Room “{name}” on server {addr}. Opponent: Network game → Rooms server → this address → join the room."),
    "cancel_game": ("Отменить", "Cancel"),
    "opponent_quit": ("Соперник вышел из игры", "Your opponent left the game"),
    "reconnecting": ("Переподключение…", "Reconnecting…"),
    "leave_q": ("Выход засчитается как поражение (чтобы продолжить позже — сначала «Сохранить»). Нажмите «В меню» ещё раз.",
                "Leaving counts as a defeat (to continue later, Save first). Click Menu again."),
    "sounds": ("Звуки", "Sounds"),
    "sound_on": ("Звук: включён", "Sound: on"),
    "sound_off": ("Звук: выключен", "Sound: off"),
    "volume": ("Громкость", "Volume"),
    "listen": ("Слушать", "Listen"),
    "sound_unavailable": ("Звуковое устройство недоступно — звуков не будет.", "No audio device — sounds are off."),
    "sound_hint": ("Нажмите на вариант, чтобы выбрать и услышать его. В бою клавиша M включает и выключает звук.",
                   "Click a variant to choose and hear it. In battle, M toggles sound."),
    "snd_cannon": ("Выстрел из пушки", "Cannon shot"),
    "snd_hit": ("Попадание в корабль или форт", "Hit on a ship or fort"),
    "snd_sink": ("Потопление корабля", "Ship sinking"),
    "snd_fort": ("Разрушение форта", "Fort destroyed"),
    "snd_cannon_1": ("Тяжёлое орудие", "Heavy gun"),
    "snd_cannon_2": ("Сухой хлопок", "Sharp crack"),
    "snd_cannon_3": ("Далёкий раскат", "Distant roll"),
    "snd_hit_1": ("Треск дерева", "Cracking wood"),
    "snd_hit_2": ("Глухой удар", "Dull thud"),
    "snd_hit_3": ("Удар со щепками", "Splinters"),
    "snd_sink_1": ("Скрип и треск", "Creak and crack"),
    "snd_sink_2": ("Разлом корпуса", "Hull breaking"),
    "snd_sink_3": ("Уходит под воду", "Going under"),
    "snd_fort_1": ("Обвал стен", "Walls collapse"),
    "snd_fort_2": ("Взрыв погреба", "Magazine blast"),
    "snd_fort_3": ("Грохот камней", "Rolling stones"),
    "save_game": ("Сохранить", "Save"),
    "load_game": ("Загрузить игру", "Load game"),
    "load_btn": ("Загрузить", "Load"),
    "delete": ("Удалить", "Delete"),
    "delete_q": ("Удалить это сохранение? Нажмите «Удалить» ещё раз.", "Delete this save? Click Delete again."),
    "save_name": ("Название сохранения", "Save name"),
    "save_default": ("Ход {n}, {t}", "Turn {n}, {t}"),
    "saved_ok": ("Игра сохранена: {name}", "Game saved: {name}"),
    "save_wait": ("Подождите, пока закончатся анимация и ход по сети, и попробуйте снова.", "Wait until animations finish, then try again."),
    "save_over": ("Партия окончена — сохранять нечего.", "The game is over — nothing to save."),
    "no_saves": ("Сохранённых игр пока нет. Сохранить партию можно кнопкой «Сохранить» во время боя.",
                 "No saved games yet. Use the Save button during a battle."),
    "load_hint": ("Партия с компьютером продолжится сразу. Сетевая партия: вы снова станете хозяином игры, а соперник подключится к вам и продолжит своим флотом.",
                  "A game vs computer resumes at once. A network game: you host again and your opponent connects to continue with their fleet."),
    "autosave": ("Автосохранение", "Autosave"),
    "turn_lc": ("ход {n}", "turn {n}"),
    "mode_ai": ("с компьютером", "vs computer"),
    "mode_net": ("по сети", "network"),
    "save_fleets": ("корабли {me}:{them}", "ships {me}:{them}"),
    "err_bad_save": ("Не удалось прочитать сохранение.", "Could not read the save."),
    "resume_game": ("Вернуться в игру", "Back to the game"),
    "resume_game_n": ("Вернуться в игру (ход {n})", "Back to the game (turn {n})"),
    "abandon_ai_q": ("Сейчас идёт партия с компьютером. Начать другую? Текущая партия будет сохранена как «Автосохранение» — её можно будет загрузить.",
                     "A game vs computer is in progress. Start another? The current one is kept as Autosave and can be loaded later."),
    "abandon_net_q": ("Сейчас идёт сетевая партия. Если начать другую, текущая будет прервана, и это засчитается как поражение (если не сохранили её кнопкой «Сохранить»).",
                      "A network game is in progress. Starting another ends it and counts as a defeat (unless you saved it)."),
    "yes_continue": ("Да, начать", "Yes, start"),
    "toward": ("на", "toward"),
    "preview": ("Показать", "Preview"),
    "ev_drift_reef": ("Буря бросила «{ship}» на риф!", "The storm wrecked {ship} on a reef!"),
    "ev_drift_shore": ("«{ship}» прижало к берегу — стоит на якоре", "{ship} pinned to the shore, at anchor"),
    "ev_drift_edge": ("«{ship}» снесло к краю карты", "{ship} drifted to the map edge"),
    "ev_drift": ("«{ship}» снесло бурей на {n} кл.", "{ship} drifted {n} cells"),
    "ev_shot": ("{who} по {tgt}: {res}", "{who} at {tgt}: {res}"),
    "ev_salvo": ("Залп ({n}) по {tgt}: {res}", "Salvo ({n}) at {tgt}: {res}"),
    "ev_sunk": ("«{ship}» потоплен!", "{ship} sunk!"),
    "ev_sunk_fort": ("«{ship}» погиб вместе с фортом", "{ship} lost with the fort"),
    "ev_fort_destroyed": ("{fort} разбит!", "{fort} destroyed!"),
    "ev_dock": ("«{ship}» встал на ремонт ({n} ход.)", "{ship} docked for repair ({n} turns)"),
    "ev_repaired": ("«{ship}» починен и спущен на воду", "{ship} repaired and launched"),
    "ev_fort_repair_start": ("Начат ремонт: {fort}", "Repair started: {fort}"),
    "ev_fort_repair_progress": ("Ремонт {fort}: осталось {n} поврежд.", "Repairing {fort}: {n} damage left"),
    "ev_fort_repaired": ("{fort} восстановлен", "{fort} restored"),
    "ev_fort_captured": ("{fort} отстроен и захвачен {side}!", "{fort} rebuilt and captured by {side}!"),
    "ev_fort_repair_cancel": ("Ремонт прерван: {fort}", "Repair stopped: {fort}"),
    "ev_fort_repair_paused": ("Ремонт приостановлен: в порту враг", "Repair paused: enemy in port"),
    "ev_royal_hold": ("{side} держат Королевский порт: {n}/3", "{side} hold the royal port: {n}/3"),
    "ev_royal_saved": ("Королевский порт {side} спасён", "{side} royal port saved"),
    "ev_turn": ("— Ход {n}: {side} —", "— Turn {n}: {side} —"),
    "fort_name": ("Форт №{n}", "Fort #{n}"),
    # ошибки
    "err_game_over": ("Игра окончена", "Game over"),
    "err_not_your_turn": ("Сейчас не ваш ход", "Not your turn"),
    "err_bad_action": ("Недопустимое действие", "Invalid action"),
    "err_wind_spun": ("Вертушку в этот ход уже крутили", "Spinner already used this turn"),
    "err_bad_ship": ("Этот корабль недоступен", "That ship is not available"),
    "err_spin_first": ("Сначала крутите вертушку", "Spin the spinner first"),
    "err_cant_move_there": ("Туда пойти нельзя", "Can't move there"),
    "err_no_shooters": ("Не выбраны стреляющие", "No shooters selected"),
    "err_cant_shoot": ("Этот корабль не может стрелять", "That unit can't fire"),
    "err_bad_target": ("Неверная цель", "Invalid target"),
    "err_out_of_range": ("Цель вне зоны обстрела", "Target out of range"),
    "err_not_damaged": ("Нет повреждений", "Not damaged"),
    "err_not_in_port": ("Корабль должен стоять в своём порту", "Ship must be in its own port"),
    "err_fort_busy": ("Форт уже ремонтируют", "Fort already under repair"),
    "err_need_crew": ("Для ремонта нужно ровно {n} корабля в порту", "Exactly {n} ships in port are needed"),
    "err_crew_in_port": ("Корабли должны стоять в порту этого форта", "Ships must be in this fort's port"),
    "err_enemy_in_port": ("В порту корабли противника", "Enemy ships in port"),
    "err_protocol": ("Ошибка протокола", "Protocol error"),
    "err_room_exists": ("На этом сервере уже есть игра", "A game already exists here"),
    "err_no_room": ("Комната не найдена", "Room not found"),
    "err_room_full": ("Комната занята", "Room is full"),
    "err_not_started": ("Игра ещё не началась", "Game not started"),
    "err_bad_map": ("Неверная карта", "Invalid map"),
    "err_forts": ("У {side} должно быть 3 форта {line} линии (сейчас {n})", "{side} need 3 forts of line {line} (now {n})"),
    "err_royal": ("Нет Королевского порта {side}", "{side} have no royal port"),
    "err_port_cap": ("У форта №{fort} мало места в порту ({cap} < 6)", "Fort #{fort} port too small ({cap} < 6)"),
    "err_port_cells": ("Гавань форта №{fort}: нужно 6–8 клеток воды вокруг форта (сейчас {n})", "Fort #{fort} harbour needs 6–8 water cells around the fort (now {n})"),
    "err_connect": ("Не все порты связаны морем", "Not all ports are connected by sea"),
    "err_conn": ("Не удалось подключиться: {e}", "Connection failed: {e}"),
    # редактор
    "ed_land": ("Суша", "Land"),
    "ed_sea": ("Море", "Sea"),
    "ed_reef": ("Риф", "Reef"),
    "ed_fort1": ("Форт I", "Fort I"),
    "ed_fort2": ("Форт II", "Fort II"),
    "ed_royal": ("Корол. порт", "Royal port"),
    "ed_erase": ("Убрать объект", "Remove object"),
    "ed_side": ("Сторона", "Side"),
    "ed_brush": ("Кисть", "Brush"),
    "ed_new": ("Новая", "New"),
    "ed_gen": ("Сгенерировать", "Generate"),
    "ed_save": ("Сохранить", "Save"),
    "ed_load": ("Открыть", "Open"),
    "ed_check": ("Проверить", "Validate"),
    "ed_ok": ("Карта готова к игре", "Map is ready to play"),
    "ed_saved": ("Сохранено: {f}", "Saved: {f}"),
    "ed_name": ("Имя файла", "File name"),
    "ed_no_port": ("Вокруг форта должно быть 6–8 клеток воды", "The fort needs 6–8 water cells around it"),
    "ed_royal_need": ("Королевский порт ставится на воду рядом с сушей", "Royal port goes on water next to land"),
    "ed_fort_need": ("Форт ставится в центр будущей гавани", "Place the fort in the centre of a harbour"),
    "ed_help": ("ЛКМ — рисовать · ПКМ — двигать карту · колесо — масштаб · [ ] — размер кисти",
                "LMB paint · RMB pan · wheel zoom · [ ] brush size"),
    "choose_file": ("Выберите карту", "Choose a map"),
    "no_files": ("В папке maps нет карт", "No maps in the maps folder"),
}

RULES_TEXT = {
    "ru": """МОРСКАЯ БАТАЛИЯ — правила (по книге О. Орлова «Кораблики и солдатики», 1989)

ЦЕЛЬ. Захватить Королевский порт противника (продержать на нём 1–2 корабля три хода противника подряд) или уничтожить весь его флот.

ФЛОТ. У каждой стороны 28 кораблей 12 типов. В начале карточки кораблей тасуются и раскладываются по портам: в три форта I линии — по 4, в два форта II линии — по 5, в один — 6.

КЛЕТКИ. В морской клетке — не больше двух кораблей (свои и чужие вместе). Если клетка наполовину суша — один корабль. Красные клетки — рифы.

ВЕРТУШКА. Восемь направлений, каждое разделено на три цвета: синий — свежий ветер, белый — штиль, красный — буря. Зелёные дуги на краю — попадание (треть окружности).

ХОД. В начале хода щёлкните по вертушке — один раз за ход. Ветер общий для всего флота: потом ходит любой корабль, по одному разу.
• Свежий ветер: попутным курсом корабль идёт на полную дальность; каждые 45° от ветра — на клетку меньше (бриг: 5-4-3-2-1).
• Штиль: ходят только корабли с вёслами или паром, в любую сторону.
• Буря: весь ваш флот вне гаваней сносит по ветру. Риф — корабль разбит; удар о берег — одна пробоина, дальше стоит на якоре; клетка с двумя кораблями — остановка перед ней.
Ход — по прямой в одном из 8 направлений. Через клетку с одним кораблём проходить можно, срезать угол между двумя клетками суши — нельзя. Можно пройти меньше максимума. В своём порту корабли можно переставлять по клеткам гавани; это считается их ходом.

СТРЕЛЬБА. Каждый корабль и форт стреляет раз за ход, до или после движения. Цель — по одной из 8 линий, не дальше дальности; суша перекрывает выстрел. Одиночные выстрелы — вертушка крутится на каждый выстрел, попадание = 1 пробоина. Залп нескольких кораблей — одна вертушка, при попадании все выстрелы сразу.

РЕМОНТ. Повреждённый корабль чинится в любом своём порту с целым фортом: за каждый ход, в который он стоит там, не ходит и не стреляет, убирается одна пробоина. Форт чинят 3 корабля в его порту — по 2 повреждения за ход. Разрушенный форт можно отстроить и захватить, если в его порту нет кораблей противника. 

ПОРТЫ. Обычный порт — прибрежная гавань: форт стоит в её центральной клетке, вокруг него 6–8 клеток воды, граница отмечена бакенами. Форт I линии — звёздчатая крепость, форт II линии — круглый редут, Королевский порт — дворец с золотыми куполами. В порт с целым фортом противника входить нельзя. В порту не больше 6 кораблей. По Королевскому порту стрелять нельзя, по вставшему на него кораблю — можно; сам он стрелять не может. Свои корабли на свою королевскую клетку не встают.

ФОРТЫ. I линии: 3 выстрела, дальность 5, разбит после 7 попаданий. II линии: 2 выстрела, дальность 4, разбит после 5.""",
    "en": """NAVAL BATTLE — rules (from O. Orlov's book "Little Ships and Soldiers", 1989)

GOAL. Capture the enemy Royal Port (hold it with 1–2 ships through three enemy turns) or destroy the whole enemy fleet.

FLEET. Each side has 28 ships of 12 types. At the start the ship cards are shuffled and dealt to the ports: 4 to each of the three 1st-line forts, 5 to two 2nd-line forts and 6 to the last one.

CELLS. A sea cell holds at most two ships (any sides). A half-land cell holds one. Red cells are reefs.

SPINNER. Eight directions, each split into three colours: blue — fresh wind, white — calm, red — storm. Green arcs on the rim mean a hit (one third of the circle).

MOVE. At the start of your turn flick the spinner — once per turn. The wind is the same for the whole fleet: then any ship may move, once each.
• Fresh wind: downwind a ship sails its full distance; each 45° off the wind costs one cell (brig: 5-4-3-2-1).
• Calm: only ships with oars or steam move, in any direction.
• Storm: your whole fleet outside harbours drifts downwind. Reef — wrecked; thrown onto the shore — one hole, then at anchor; a cell with two ships — stops before it.
Moves are straight lines in one of 8 directions. You may pass a cell with one ship but not cut a corner between two land cells. You may move less than the maximum. Inside your own port ships also shift between harbour cells; this counts as their move.

FIRE. Each ship and fort fires once per turn, before or after moving. The target must lie on one of 8 lines within range; land blocks fire. Single shots — one spin per shot, a hit = 1 hole. A salvo of several ships — one spin, a hit lands all shots at once.

REPAIR. A damaged ship repairs in any own port with a standing fort: each turn it stays there without moving or firing removes one hole. A fort is repaired by 3 ships in its port — 2 damage per turn. A destroyed fort can be rebuilt and captured if no enemy ships are in its port. 

PORTS. A regular port is a coastal harbour: the fort stands in its central cell, surrounded by 6–8 water cells marked off by buoys. A 1st-line fort is a star fortress, a 2nd-line fort is a round redoubt, the Royal Port is a palace with golden domes. You can't enter a port whose enemy fort still stands. A port holds at most 6 ships. The Royal Port itself can't be shot at, but a ship standing on it can; that ship can't fire. Your own ships can't stand on your own royal cell.

FORTS. 1st line: 3 shots, range 5, destroyed after 7 hits. 2nd line: 2 shots, range 4, destroyed after 5.""",
}


def lang():
    return LANG[0]


def tr(key, **kw):
    v = S.get(key)
    if v is None:
        return key
    v = v[0] if LANG[0] == "ru" else v[1]
    if kw and isinstance(v, str):
        try:
            return v.format(**kw)
        except (KeyError, IndexError):
            return v
    return v


SIDE_KEYS = {0: "side0", 1: "side1"}   # меняется в игре с компьютером: красные / синие


def set_side_names(k0, k1):
    SIDE_KEYS[0], SIDE_KEYS[1] = k0, k1


def side_name(side, gen=False):
    return tr(SIDE_KEYS[side] + ("_gen" if gen else ""))


def type_name(key):
    t = TYPES[key]
    return t.name_ru if LANG[0] == "ru" else t.name_en


def ship_name(ship):
    n = ship.name
    return n[0] if LANG[0] == "ru" else n[1]


def dir_name(d):
    return tr("dir")[d]


def col_label(x):
    s = ""
    x += 1
    while x:
        x, r = divmod(x - 1, 26)
        s = chr(65 + r) + s
    return s


def cell_label(x, y):
    return f"{col_label(x)}{y + 1}"
