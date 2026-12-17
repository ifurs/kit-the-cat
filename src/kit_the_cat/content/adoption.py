"""A family for a single pet (roadmap GG-4): an egg nobody came for becomes the heir (`adopt=`), of any species.
The recurring cast are the ones who find it and help, never partners. After the adoption the «our child grows»
chain (dsl.FIRST_CHILD) starts by itself, like for a born child.
Placeholders: {name}, cases {name_gen}…, pairs {він|вона}.
"""
from .dsl import ch, ev, o

SINGLE = dict(stage=(3, 4), years=(25, 62), partner=False, noflag="adopted")

ADOPTION = [
    ev("adopt_ostap_egg", "Лікар Остап дзвонить пізно ввечері: під дверима клініки хтось лишив яйце в коробці з-під "
       "взуття, загорнуте в шарф. Записки нема. «Я його зігрів, але в мене кіт і три папуги. Може, ти?»",
       ch("Забрати яйце додому", o("Коробку поставили біля батареї, шарф лишили. Уночі яйце тихенько постукало "
                                   "зсередини, ніби казало «я тут».", adopt=True, love=4, mood=15, cast={"ostap": 2}),
          auto="love"),
       ch("Шукати йому родину", o("Ти {обдзвонив|обдзвонила} пів району. Яйце забрала пара з п'ятого поверху й тепер щонеділі "
                                  "надсилає тобі фото.", love=2, blat=3, cast={"ostap": 1}), auto="patriot"),
       ch("Сказати, що {не готовий|не готова}", o("Остап зітхнув: «Розумію». Наступного дня яйце забрала медсестра. Ти чомусь "
                                      "думаєш про нього весь тиждень.", mood=-6, dark=1), auto="dark"),
       req=dict(SINGLE, cast={"ostap": 0}), w=2, bg="hospital", once=True),
    ev("adopt_gavryk_egg", "Двірняга Гаврик прийшов до дверей і обережно, як кришталь, поклав на поріг яйце. "
       "Тепле. Гаврик сів і дивиться на {name_acc} так, ніби все вже вирішено.",
       ch("Узяти в родину", o("Гаврик гавкнув один раз, схвально, і пішов. Тепер щоранку він перевіряє, чи яйце "
                              "на місці.", adopt=True, love=3, mood=12, cast={"gavryk": 2}), auto="love"),
       ch("Віднести лікарю Остапу", o("Остап сказав, що яйце здорове, і знайшов йому дім. Гаврик два дні на тебе "
                                      "ображався.", int=1, cast={"gavryk": -1, "ostap": 1}), auto="mystic"),
       ch("Почастувати Гаврика ковбасою", o("Гаврик з'їв ковбасу, забрав яйце й поніс сусідам. Через "
                                            "тиждень там уже співають колискові.", glutton=1, mood=-2, cast={"gavryk": 1}), auto="glutton"),
       req=dict(SINGLE, cast={"gavryk": 1}), w=2, bg="khrushchovka", once=True),
    ev("adopt_shelter_day", "У притулку на Подолі день відкритих дверей. Між мисками й вольєрами стоїть інкубатор "
       "із табличкою: «Ці яйця чекають на свою родину». Волонтерка вже несе тобі анкету.",
       ch("Заповнити анкету", o("Анкета на чотири сторінки, співбесіда й перевірка житла. Через місяць тобі "
                                "віддали яйце й пакет порад.", adopt=True, love=3, fin=2, mood=10), time="1m",
          auto="love"),
       ch("Стати {волонтером|волонтеркою}", o("Тепер ти щосуботи миєш миски й міняєш лампи. Яйця вилуплюються, а ти щоразу "
                                "плачеш.", love=3, patriot=1, mood=6), auto="patriot"),
       ch("Задонатити й піти", o("Донат пішов на нову лампу для інкубатора. На табличці з'явилося «дякую» і твоє ім'я.",
                                 money=-150, love=1)),
       req=dict(SINGLE), w=1, bg="kyiv", once=True),
]
