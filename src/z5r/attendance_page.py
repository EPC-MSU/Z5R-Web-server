from datetime import datetime
from datetime import timedelta
from .common import em_marine
from .dbz5r import DbZ5R

DAY_TO_SHOW = 21


def get_attendance_page():
    head = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
    <title>Z5R attendance</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta charset="UTF-8">
    <style>
    .collapsible {
      background-color: #777;
      color: white;
      cursor: pointer;
      padding: 5px;
      width: 100%;
      border: 2px solid #888;
      text-align: left;
      outline: none;
      font-size: 15px;
    }

    .active, .collapsible:hover {
      background-color: #555;
    }

    .content {
      padding: 0 5px;
      display: none;
      overflow: hidden;
      background-color: #f1f1f1;
    }

    table, th, td {
      border: 1px solid black;
      border-collapse: collapse;
      padding: 5px;
      spacing: 5px;
      text-align: center
    }

    div {
      padding: 5px;
    }
    </style>
    </head>
    <body>
    <h1 style="text-align: center;">Z5R-Web general attendance</h1>
    <div border="dotted" font-size="10px">
    <a href="/attendance_filter">Attendance by filter</a>
    </div>
    """

    tail = """

    <script>
    var coll = document.getElementsByClassName("collapsible");
    var i;

    for (i = 0; i < coll.length; i++) {
      coll[i].addEventListener("click", function() {
        this.classList.toggle("active");
        var content = this.nextElementSibling;
        if (content.style.display === "block") {
          content.style.display = "none";
        } else {
          content.style.display = "block";
        }
      });
    }
    </script>

    </body>
    </html>
    """

    answer = head

    dbcon = DbZ5R()
    dbcon.db_connect()

    total_start = datetime.now()

    start = datetime.now() - timedelta(days=(DAY_TO_SHOW - 1))
    first_day = start.strftime("%Y-%m-%d")
    last_day = datetime.now().strftime("%Y-%m-%d")

    start_time = datetime.now()
    user_cards = dbcon.get_reg_user_card_events_per_day(first_day, last_day)
    print("\n____time to get user cards", datetime.now() - start_time)

    start_time = datetime.now()
    free_cards = dbcon.get_free_reg_cards_events_per_day(first_day, last_day)
    print("\n____time to get free cards", datetime.now() - start_time)

    start_time = datetime.now()
    un_cards = dbcon.get_unregistered_cards_events_per_day(first_day, last_day)
    print("\n____time to get unreg cards", datetime.now() - start_time)

    for day_i in range(0, DAY_TO_SHOW):
        day = start + timedelta(days=day_i)
        day = day.date()

        answer += '<button type="button" class="collapsible">{}</button>'.format(day.strftime('%d %b'))
        answer += '<table class="content">'
        answer += """<tr>
        <th>Name</th>
        <th>Card HEX</th>
        <th>Card Em-Marine</th>
        <th>First event</th>
        <th>Last event</th>
        </tr>"""

        for i, card in enumerate(user_cards):
            if card[0] != day:
                user_cards = user_cards[i:]
                break

            card_id = "{:012X}".format(card[2])
            answer += '<tr><td style="text-align:left">{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>'.format(
                card[1], card_id, em_marine(card_id), card[3], card[4])

        for i, card in enumerate(free_cards):
            if card[0] != day:
                free_cards = free_cards[i:]
                break

            card_id = "{:012X}".format(card[1])
            answer += '<tr><td style="text-align:left">{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>'.format(
                "[Резерв]", card_id, em_marine(card_id), card[2], card[3])

        for i, card in enumerate(un_cards):
            if card[0] != day:
                un_cards = un_cards[i:]
                break

            card_id = "{:012X}".format(card[1])
            answer += '<tr><td style="text-align:left">{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>'.format(
                "[Не зарегистрирована]", card_id, em_marine(card_id), card[2], card[3])

        answer += "</table>"

    print("\n_____Total time", datetime.now() - total_start)
    dbcon.db_close()
    answer += tail
    return answer
