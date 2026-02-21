FRONT_CARD_TEMPLATE = """

<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;700&display=swap" rel="stylesheet" />
    <title>Front of ID Card</title>
    <style>

      :root {{
        --height: 250px;
        --width: 400px;
        --accent: #d6b36b;
        --primary: #0d3b56;
        --light-primary: #104866;
        --dark-primary: #092c3f;
      }}
      html {{
        display: flex;
        justify-content: center;
        align-items: center;
        height: var(--height);
      }}
      body {{
        width: var(--width);
        height: var(--height);
        display: flex;
        justify-content: center;
        font-family: "Montserrat", system-ui;
      }}
      .card-front {{
        border-radius: 10px;
        width: 100%;
        height: 100%;
        background: linear-gradient(45deg, var(--dark-primary), var(--light-primary));
        color: var(--accent);
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        align-items: center;
        box-sizing: border-box;
      }}
      .logo {{
        width: 80px;
        height: 80px;
        display: block;
        margin: 0 auto 10px;
      }}

      .motto {{
        font-size: 11px;
        text-align: center;
      }}
      .school-name {{
        font-size: 20px;
        font-weight: bold;
        text-align: center;
      }}
      .role {{
        margin-top: 20px;
        width: 100%;
        background-color: var(--accent);
        font-size: 13px;
        height: 30px;
        display: flex;
        justify-content: center;
        align-items: center;
        color: var(--primary);
        font-size: 12px;
        font-weight: 600;
      }}
      .footer {{
        font-size: 9px;
        text-align: center;
        width: calc(var(--width) - 20px);
        padding: 0 20px;
      }}
    </style>
  </head>
  <body>
    <div class="card-front">
      <img class="logo" src="{school_logo_src}" />
      <div class="motto">{school_motto}</div>
      <div class="school-name">{school_name}</div>
      <div class="role">{role}</div>
      <p class="footer">This card is the property of <strong>{school_name}</strong>, issued via MegaLearn. Unauthorized duplication is strictly prohibited.</p>
    </div>
  </body>
</html>

"""


BACK_CARD_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;700&display=swap" rel="stylesheet" />
    <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Ethiopic&display=swap" rel="stylesheet" />
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet" />
    <title>Back of ID Card</title>
    <style>
      :root {{
        --height: 250px;
        --width: 400px;
        --accent: #d6b36b;
        --light-accent: #f0ce89;
        --dark-accent: #7e5f22;
        --primary: #0d3b56;
        --light-primary: #104866;
        --dark-primary: #092c3f;
      }}
      html {{
        display: flex;
        justify-content: center;
        align-items: center;
        height: var(--height);
      }}
      body {{
        width: var(--width);
        height: var(--height);
        display: flex;
        justify-content: center;
        align-items: center;
        font-family: "Montserrat", system-ui;
        font-family: "Noto Sans Ethiopic", system-ui;
      }}
      .card-back {{
        border-radius: 10px;
        width: 100%;
        height: 100%;
        background: linear-gradient(45deg, var(--dark-accent), var(--light-accent));
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-sizing: border-box;
        position: relative;
        overflow: hidden;
      }}
      .info {{
        height: 95%;
        align-self: flex-end;
        width: 300px;
        margin-left: 15px;
        position: relative;
      }}
      .info h1 {{
        margin: 0;
        font-size: 15px;
        color: var(--primary);
        font-weight: bold;
      }}
      .info h2 {{
        margin: 10px 0 6px 0;
        font-size: 13px;
        font-weight: bold;
        color: var(--primary);
        text-decoration: underline;
      }}
      table td {{
        font-size: 13px;
        color: var(--primary);
        font-weight: bold;
        padding: 2px 5px;
        vertical-align: middle;
      }}
      table i {{
        color: var(--light-primary);
      }}
      .photo-qr-bg {{
        position: absolute;
        height: 120%;
        width: 180px;
        bottom: 0;
        right: 0;
        transform: translateX(50px) rotate(8deg);
        transform-origin: left bottom;
        background-color: var(--primary);
      }}
      .images {{
        position: relative;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        z-index: 1;
        padding-right: 5.5px;
      }}
      .photo {{
        margin-bottom: 40px;
        width: 90px;
        height: 90px;
        border-radius: 50%;
        border: 2px solid var(--accent);
      }}
      .qr {{
        width: 90px;
        height: 90px;
      }}
      .sn {{
        color: var(--dark-primary);
        font-weight: bold;
        font-size: 13px;
        position: absolute;
        bottom: 0;
        left: 0;
      }}
    </style>
  </head>
  <body>
    <div class="card-back">
      <div class="info">
        <h1>{full_name}</h1>
        <h2>{role} ID Card | የተማሪ መታወቂያ ካርድ</h2>
        <table>
          <tr>
            <td><i class="fa-solid fa-id-card"></i></td>
            <td>{user_id}</td>
          </tr>
          <tr>
            <td><i class="fa-solid fa-venus-mars"></i></td>
            <td>{user_gender}</td>
          </tr>
          <tr>
            <td><i class="fa-solid fa-calendar-day"></i></td>
            <td>{user_dob}</td>
          </tr>
          <tr>
            <td><i class="fa-solid fa-calendar-xmark"></i></td>
            <td>{doe}</td>
          </tr>
          <tr>
            <td><i class="fa-solid fa-location-dot"></i></td>
            <td>{user_address}</td>
          </tr>
        </table>
        <p class="sn">SN: {sn}</p>
      </div>
      <div class="images">
        <img class="photo" src="{user_profile_url}" />
        <img class="qr" src="{qr_code}" />
      </div>
      <div class="photo-qr-bg"></div>
    </div>
  </body>
</html>
"""
