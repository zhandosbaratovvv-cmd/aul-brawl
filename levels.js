// Уровни, волны, боссы и сюжет. Все персонажи вымышленные.
const SPEAKERS = {
  mergen:   { name: 'Мерген', face: 'archer' },
  paluan:   { name: 'Палуан', face: 'tank' },
  batyr:    { name: 'Батыр', face: 'sword' },
  aksakal:  { name: 'Жумабек-ата', face: 'aksakal' },
  bolat:    { name: 'Бригадир Болат', face: 'bolat' },
  ataman:   { name: 'Атаман Жолбарыс', face: 'ataman' },
  apai:     { name: 'Апай с тапком', face: 'apai' },
  tursynbay:{ name: 'Тұрсынбай', face: 'bazarking' },
  robot:    { name: 'ЭШ-Жан', face: 'robot' },
  zhadybek: { name: 'Жадыбек', face: 'zhadybek' },
  sheep:    { name: 'Шашлычок', face: 'sheep' },
  narrator: { name: '', face: null },
};

// Короткие хелперы для волн: wv('gopnik',3,'goose',2)
const wv = (...a) => { const out = []; for (let i = 0; i < a.length; i += 2) out.push([a[i], a[i + 1]]); return out; };

const LEVELS = [
  {
    name: 'Аул «Жаңа Жол»', sub: 'Кто украл баранов?', bg: 'aul', music: 'aul', ml: [1, 3],
    zones: [
      { at: 300,  hint: 'move', waves: [wv('goose', 3)] },
      { at: 900,  hint: 'skills', waves: [wv('gopnik', 2), wv('goose', 2, 'gopnik', 1)] },
      { at: 1600, hint: 'dodge', waves: [wv('gopnik', 3), wv('dog', 2), wv('goose', 4)] },
      { at: 2300, hint: 'loot', waves: [wv('gopnik', 3, 'dog', 1), wv('gopnik', 4), wv('goose', 3, 'dog', 2)] },
      { at: 3000, hint: 'team', waves: [wv('gopnik', 4), wv('dog', 3, 'goose', 2), wv('gopnik', 3, 'dog', 2)], elite: 1 },
      { at: 3700, waves: [wv('goose', 5), wv('gopnik', 4, 'dog', 1), wv('gopnik', 3, 'dog', 3)] },
      { at: 4400, waves: [wv('gopnik', 5), wv('dog', 4), wv('gopnik', 4, 'goose', 3)], elite: 1 },
      { at: 5100, waves: [wv('gopnik', 4, 'dog', 2), wv('gopnik', 5, 'goose', 2), wv('dog', 4, 'gopnik', 2)], elite: 2 },
    ],
    boss: { at: 5900, type: 'tractor' },
    intro: [
      ['narrator', 'Аул «Жаңа Жол». Пять утра. Петух ещё спит. Дед Жумабек — уже нет.'],
      ['aksakal', 'Әй, балалар! Тұрыңдар! Беда-а-а!'],
      ['batyr', 'Ата, что случилось? Опять интернет пропал?'],
      ['aksakal', 'Хуже! Қойлар жоқ! Все бараны пропали! Все триста штук!'],
      ['paluan', 'Как все?! А мой любимый... Шашлычок?!'],
      ['mergen', 'Ты назвал барана Шашлычок? ...Ладно, это многое объясняет.'],
      ['aksakal', 'Ночью приезжал трактор, а с ним пацаны в спортивках. Семечки по всему аулу!'],
      ['batyr', 'Ата, не переживай. Найдём их и поговорим. По-пацански.'],
      ['aksakal', 'Только по огороду апашки не бегайте! Алға, батырлар!'],
      ['narrator', 'Управление объясним по ходу. Начните с гусей — они первые начали.'],
    ],
    outro: [
      ['bolat', 'Ой-бой, хватит! Я только водитель! Мне сказали «вези баранов в степь» — я и повёз!'],
      ['paluan', 'Кто сказал? Сен кімсің вообще?'],
      ['bolat', 'Я Болат! Бригадир! У меня трактор в кредит, мне деньги нужны были!'],
      ['mergen', 'А Шашлычок там был? Белый, с чёрным ухом?'],
      ['bolat', 'Там все белые с чёрным ухом... Их Атаман Жолбарыс в степь угнал. На мотоциклах.'],
      ['batyr', 'Баранов? На мотоциклах? Это как вообще?'],
      ['bolat', 'В коляске. По трое. Не спрашивай.'],
      ['aksakal', 'Балалар, вот вам баурсаки в дорогу. Степь большая, шакалы голодные. Абайлаңдар!'],
    ],
  },
  {
    name: 'Бескрайняя степь', sub: 'Шакалы и «Уралы»', bg: 'steppe', music: 'steppe', ml: [4, 6],
    zones: [
      { at: 500,  waves: [wv('jackal', 3), wv('bandit', 2, 'jackal', 2)] },
      { at: 1200, waves: [wv('bandit', 3), wv('slinger', 2, 'jackal', 2), wv('biker', 1, 'bandit', 2)] },
      { at: 1900, waves: [wv('jackal', 5), wv('slinger', 3), wv('bandit', 3, 'biker', 1)], elite: 1 },
      { at: 2600, waves: [wv('biker', 2, 'jackal', 2), wv('bandit', 4), wv('slinger', 2, 'jackal', 3)] },
      { at: 3300, waves: [wv('bandit', 3, 'slinger', 2), wv('biker', 2, 'bandit', 2), wv('jackal', 6)], elite: 1 },
      { at: 4000, waves: [wv('slinger', 3, 'jackal', 3), wv('bandit', 4, 'biker', 1), wv('biker', 3)] },
      { at: 4700, waves: [wv('jackal', 4, 'bandit', 2), wv('slinger', 3, 'biker', 2), wv('bandit', 5)], elite: 2 },
      { at: 5400, waves: [wv('bandit', 4, 'slinger', 2), wv('biker', 2, 'jackal', 4), wv('bandit', 3, 'slinger', 3)], elite: 2 },
    ],
    boss: { at: 6200, type: 'ataman' },
    intro: [
      ['narrator', 'Степь. Ветер. Где-то вдали — звук «Урала» без глушителя.'],
      ['mergen', 'Следы копыт и мотоциклов. Странная комбинация.'],
      ['paluan', 'Пацаны, я баурсаки съел. Все. Простите.'],
      ['batyr', 'Все сорок?! Палуан, это был наш стратегический запас!'],
      ['paluan', 'Стресс, бауырым. Я заедаю стресс.'],
    ],
    outro: [
      ['ataman', 'Стоп-стоп! Мир, дружба, кумыс! Я просто курьер, бауырым!'],
      ['batyr', 'Курьер? На «Урале» с пулемётом?'],
      ['ataman', 'Это не пулемёт, это кумысомёт! Свежий кумыс, с доставкой!'],
      ['mergen', 'Где бараны?'],
      ['ataman', 'Продал оптом на базар в райцентр. Там Тұрсынбай всё скупает. Даже то, что не продаётся.'],
      ['paluan', 'Значит, на базар. Апа говорила: на базар без пакета не ходи.'],
      ['ataman', 'Только Апай с тапком не злите. Я раз разозлил... до сих пор след на спине.'],
    ],
  },
  {
    name: 'Базар в райцентре', sub: 'Всё по оптовой цене', bg: 'bazar', music: 'bazar', ml: [7, 9],
    zones: [
      { at: 500,  waves: [wv('swindler', 3), wv('tomato', 2, 'runner', 2)] },
      { at: 1200, waves: [wv('swindler', 3, 'runner', 2), wv('tomato', 3), wv('guard', 1, 'swindler', 2)] },
      { at: 1900, waves: [wv('runner', 5), wv('guard', 2, 'tomato', 2), wv('swindler', 4)], elite: 1 },
      { at: 2600, boss: 'apai', waves: [wv('swindler', 2)] },
      { at: 3300, waves: [wv('tomato', 3, 'runner', 3), wv('guard', 2, 'swindler', 2), wv('swindler', 5)], elite: 1 },
      { at: 4000, waves: [wv('guard', 2, 'tomato', 3), wv('runner', 6), wv('swindler', 3, 'guard', 1)] },
      { at: 4700, waves: [wv('swindler', 4, 'tomato', 2), wv('guard', 3), wv('runner', 4, 'tomato', 2)], elite: 2 },
      { at: 5400, waves: [wv('guard', 2, 'swindler', 3), wv('tomato', 4, 'runner', 2), wv('guard', 3, 'swindler', 2)], elite: 2 },
    ],
    boss: { at: 6200, type: 'bazarking' },
    intro: [
      ['narrator', 'Районный базар. Здесь можно купить всё: от «Абибаса» до слегка б/у счастья.'],
      ['batyr', 'Апа, сколько стоит?'],
      ['narrator', 'Торговка: «Для тебя, бауырым, — как для родного: в два раза дороже!»'],
      ['mergen', 'Бараны где-то здесь. Я чую запах... шашлыка. Нет! Не надо!'],
      ['paluan', 'Пацаны, держите карманы. Тут даже карманы воруют.'],
    ],
    outro: [
      ['tursynbay', 'Ладно, ладно! Баранов у меня нет! Я их перепродал... одному очень богатому человеку.'],
      ['mergen', 'Кому?'],
      ['tursynbay', 'Жадыбек Миллиардерович! Скупает всё: баранов, уголь, даже облака над разрезом.'],
      ['paluan', 'Зачем ему триста баранов?'],
      ['tursynbay', 'Хочет самый большой в мире бешбармак и продать его как NFT. Метаверс-бешбармак!'],
      ['batyr', 'А что такое NFT?'],
      ['mergen', 'Это когда платишь за картинку барана, а барана нет.'],
      ['batyr', 'Так это же просто обман.'],
      ['tursynbay', 'Это инвестиция! ...Его роботы возят баранов через угольный разрез. Идите, если не боитесь.'],
    ],
  },
  {
    name: 'Угольный разрез', sub: 'Тут копают глубже, чем ваш дед — огород', bg: 'mine', music: 'mine', ml: [10, 12],
    carts: true,
    zones: [
      { at: 500,  waves: [wv('minebot', 2), wv('drone', 2, 'minebot', 1)] },
      { at: 1200, carts: 5, waves: [wv('minebot', 3), wv('drillbot', 1, 'drone', 2), wv('minebot', 2, 'drone', 2)] },
      { at: 1900, waves: [wv('drone', 4), wv('minebot', 3, 'drillbot', 1), wv('minebot', 4)], elite: 1 },
      { at: 2600, carts: 4, waves: [wv('drillbot', 2, 'minebot', 2), wv('drone', 3, 'minebot', 2), wv('drillbot', 3)] },
      { at: 3300, waves: [wv('minebot', 4, 'drone', 2), wv('drillbot', 2, 'drone', 2), wv('minebot', 5)], elite: 1 },
      { at: 4000, carts: 4, waves: [wv('drone', 5), wv('minebot', 3, 'drillbot', 2), wv('minebot', 3, 'drone', 3)] },
      { at: 4700, waves: [wv('minebot', 4, 'drillbot', 2), wv('drone', 4, 'minebot', 2), wv('drillbot', 3, 'minebot', 2)], elite: 2 },
      { at: 5400, carts: 3.5, waves: [wv('minebot', 5, 'drone', 2), wv('drillbot', 3, 'drone', 3), wv('minebot', 4, 'drillbot', 2)], elite: 2 },
    ],
    boss: { at: 6200, type: 'excavator', carts: 6 },
    intro: [
      ['narrator', 'Угольный разрез. Такой глубокий, что внизу уже другой часовой пояс.'],
      ['paluan', 'Смотрите, роботы! С касками! И с логотипом «Жадыбек Групп».'],
      ['mergen', 'И вагонетки сами катаются. Не стойте на рельсах, бауырлар!'],
      ['batyr', 'Я в детстве мечтал стать шахтёром. Но мама сказала: «Сначала доешь».'],
    ],
    outro: [
      ['robot', 'ОШИБКА. ОШИБКА. БАРАН НЕ НАЙДЕН. ПЕРЕХОЖУ В РЕЖИМ... ЧАЕПИТИЯ.'],
      ['paluan', 'Кажется, мы его сломали. Или он просто устал.'],
      ['mergen', 'Смотрите! Следы копыт ведут к золотому дворцу за отвалом!'],
      ['batyr', 'Там юрта из золота. И она... на ногах?!'],
      ['aksakal', '(по телефону) Алло, балалар! Соседка говорит, вы в интернете! Вы там поели?'],
      ['paluan', 'Ата, мы у логова злодея!'],
      ['aksakal', 'Сначала поешьте, потом логово. Жадыбека этого я знаю — в школе у всех баурсаки отбирал.'],
      ['batyr', 'Ну всё. Теперь это личное.'],
    ],
  },
  {
    name: 'Золотая резиденция', sub: 'Логово Жадыбека', bg: 'lair', music: 'lair', ml: [13, 15],
    zones: [
      { at: 500,  waves: [wv('bodyguard', 2, 'prman', 1), wv('lawyer', 2, 'bodyguard', 1)] },
      { at: 1200, waves: [wv('bodyguard', 3), wv('prman', 2, 'lawyer', 2), wv('bodyguard', 2, 'swindler', 3)] },
      { at: 1900, waves: [wv('lawyer', 3, 'minebot', 2), wv('bodyguard', 3, 'prman', 2), wv('drone', 3, 'bodyguard', 2)], elite: 1 },
      { at: 2600, waves: [wv('biker', 2, 'bodyguard', 2), wv('prman', 3, 'lawyer', 2), wv('bodyguard', 4)], elite: 1 },
      { at: 3300, waves: [wv('guard', 3, 'lawyer', 2), wv('bodyguard', 3, 'drillbot', 1), wv('prman', 3, 'jackal', 4)], elite: 1 },
      { at: 4000, waves: [wv('bodyguard', 4, 'prman', 2), wv('lawyer', 4, 'drone', 2), wv('bodyguard', 5)], elite: 2 },
      { at: 4700, waves: [wv('bodyguard', 3, 'lawyer', 3), wv('minebot', 3, 'prman', 3), wv('bodyguard', 4, 'biker', 2)], elite: 2 },
    ],
    boss: { at: 5500, type: 'zhadybek' },
    intro: [
      ['narrator', 'Золотая резиденция. Даже комары тут в золотых очках.'],
      ['mergen', 'Слышите? Бэээ... Это наши! Они где-то там!'],
      ['paluan', 'Держись, Шашлычок! Палуан идёт!'],
      ['batyr', 'Пацаны. Что бы ни случилось — вы лучшие бауырлар на свете.'],
      ['paluan', 'Батыр, не надо, я сейчас заплачу. Давай сначала побьём, потом поплачем.'],
    ],
    outro: [
      ['zhadybek', 'Ладно... забирайте своих баранов... Но NFT я всё равно продам!'],
      ['mergen', 'Продавай. Картинку. Без баранов.'],
      ['sheep', 'Бэ-э-э-э-э!'],
      ['paluan', 'Шашлычок! Ты живой! ...Всё, переименовываю тебя. Будешь Батыр.'],
      ['batyr', 'Эй! Это моё имя!'],
      ['aksakal', 'Молодцы, балалар! Весь аул гордится! Будет той! Бешбармак — настоящий, не NFT!'],
      ['narrator', 'Триста баранов вернулись в аул. А Жадыбек теперь пасёт их сам. Говорят, ему даже нравится.'],
    ],
  },
];

// Подсказки обучения (первые минуты 1-го уровня)
const HINTS = {
  move:   'WASD / стрелки — ходить.  H или ЛКМ — бить (можно зажать). Бейте гусей!',
  skills: 'J, K, L — умения класса (смотрите панель внизу). У каждого своя перезарядка.',
  dodge:  'ПРОБЕЛ — уклон-кувырок (неуязвимость). U — УЛЬТА, копится от нанесённого урона.',
  loot:   'С врагов падает шмот — ТОЛЬКО ВАШ. Наступите, чтобы подобрать. E — надеть последнее, I — инвентарь.',
  team:   'Держитесь вместе: «Бауырлар бірге!» даёт +урон и +защиту. Упал друг — встаньте рядом, чтобы поднять!',
  level:  'Новый уровень! В инвентаре (I) → вкладка «Таланты» можно вложить очко.',
};

// Фразы врагов (иногда кричат)
const BARKS = {
  goose: ['Га-га-га!', 'ГА!', 'Ш-ш-ш!'],
  gopnik: ['Э, сен кімсің?', 'Семечки есть?', 'Чё такой дерзкий?', 'Ты с какого района?'],
  dog: ['Гав!', 'Р-р-р!'],
  jackal: ['Ау-у-у!', 'Хи-хи-хи!'],
  bandit: ['Кошелёк или баран!', 'Это наша степь!'],
  slinger: ['Лови камушек!'],
  biker: ['Р-р-РРР-ДЫН!', 'Дорогу «Уралу»!'],
  swindler: ['Угадай, где шарик!', 'Без обмана, бауырым!'],
  tomato: ['Помидоры свежие! Лови!', 'Бесплатно! Почти!'],
  runner: ['Чья сумка? Моя сумка!'],
  guard: ['Сюда нельзя, бауырым.', 'Пропуск есть?'],
  minebot: ['ДОБЫЧА. ДОБЫЧА.', 'ПЛАН — 300%.'],
  drone: ['Ж-ж-ж-ж...'],
  drillbot: ['БУРЮ!'],
  bodyguard: ['Шеф занят.', 'Без записи нельзя.'],
  prman: ['Улыбочку! Для сторис!', 'Лайк, подписка!'],
  lawyer: ['Это всё законно! Почти!', 'У меня справка!'],
};

const BOSS_LINES = {
  tractor: ['Кто трактор трогал?! Он в кредите!', 'Беларусь — сила!'],
  apai: ['Кто тут без очереди?!', 'Тапок не промахивается!', 'Обувь снимите!'],
  ataman: ['Эй, пешеходы! Дорогу «Уралу»!', 'Кумыс по-быстрому!'],
  bazarking: ['Всё оригинал! Скидка — кулаком!', 'Абибас — лучший бренд!'],
  excavator: ['ОБНАРУЖЕНЫ ПАЦАНЫ. НАЧИНАЮ ВСКРЫШНЫЕ РАБОТЫ.', 'УГОЛЬ. БОЛЬШЕ УГЛЯ.'],
  zhadybek: [
    'Добро пожаловать! Тапочки снимайте, ковры персидские. Почти.',
    'Это не воровство — это ИНВЕСТИЦИИ! Робо-Юрта, активация!',
    'Алтын Қошқар, ко мне! Золотой баран — моя последняя надежда!',
  ],
};

// Наборы приёмов боссов. moves: вес выбора. Фазы по доле HP.
const BOSS_AI = {
  tractor: {
    summon: ['gopnik', 'goose'], proj: 'nut', rain: 'hay',
    phases: [
      { hp: 1.0, moves: { charge: 3, melee: 2, fan: 2, summon: 1 }, speed: 1 },
      { hp: 0.5, moves: { charge: 3, melee: 1, fan: 2, rain: 2, summon: 1, slam: 1 }, speed: 1.25 },
    ],
  },
  apai: {
    summon: ['swindler'], proj: 'tapok', rain: 'tapok',
    phases: [
      { hp: 1.0, moves: { melee: 4, boomerang: 3, slam: 1 }, speed: 1 },
      { hp: 0.5, moves: { melee: 3, boomerang: 3, slam: 2, jump: 2 }, speed: 1.25 },
    ],
  },
  ataman: {
    summon: ['jackal', 'bandit'], proj: 'kumys', rain: 'tire',
    phases: [
      { hp: 1.0, moves: { charge: 4, fan: 2, summon: 1, melee: 1 }, speed: 1 },
      { hp: 0.5, moves: { charge: 3, fan: 2, rain: 2, summon: 1, jump: 1 }, speed: 1.3 },
    ],
  },
  bazarking: {
    summon: ['swindler', 'runner', 'tomato'], proj: 'shoe', rain: 'melon',
    phases: [
      { hp: 1.0, moves: { fan: 3, melee: 2, summon: 2, spin: 1 }, speed: 1 },
      { hp: 0.55, moves: { fan: 2, rain: 3, spin: 2, summon: 1, slam: 1 }, speed: 1.2 },
    ],
  },
  excavator: {
    summon: ['minebot', 'drone'], proj: 'coal', rain: 'coal',
    phases: [
      { hp: 1.0, moves: { slam: 3, rain: 2, laser: 2, summon: 1 }, speed: 1 },
      { hp: 0.5, moves: { slam: 2, rain: 3, laser: 3, summon: 1, charge: 1 }, speed: 1.3 },
    ],
  },
  zhadybek: {
    summon: ['bodyguard', 'prman', 'lawyer'], proj: 'coin', rain: 'coin',
    phases: [
      { hp: 1.0, form: 0, moves: { fan: 3, melee: 2, summon: 2, flash: 2 }, speed: 1 },
      { hp: 0.66, form: 1, moves: { rain: 3, slam: 2, laser: 2, summon: 1, charge: 1 }, speed: 1.1, proj: 'rocket', rain2: 'rocket' },
      { hp: 0.33, form: 2, moves: { charge: 4, jump: 3, rain: 2, spin: 1 }, speed: 1.45 },
    ],
  },
};
