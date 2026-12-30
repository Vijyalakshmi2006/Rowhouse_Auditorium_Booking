# Rowhouse · Auditorium booking

**[Open the live app](https://div68143.github.io/sb1-jw5hhy/)**

## Public edition

The live version uses [web](web/) on GitHub Pages and a [shared data service](service/) with persistent storage. It opens a new workspace automatically. Use **Workspace** to copy the private key for use on another device. Keep it confidential. Use test data only.

Create an item and share its invitation link with another browser or device. Each organizer controls their own records. Use a private window to try the guest flow.

## Local Python edition

The original Python application below runs independently with local accounts and its own database. Local and online data are separate.

Schedule performances, choose seats on a 10 × 10 map, issue a booking reference and print or cancel tickets.

1. The first local account is the organizer. Register it before allowing other people to connect. Create a future show with a venue and local start time.
2. Use a private browser window for another account. Select one to six seats or use **Find adjacent pair** to choose the first free pair near the center of a row.
3. Confirm and refresh the organizer view. Reserved seats are grey. Cancel from the booking account before showtime to release the seats.

A unique show and seat constraint protects inventory. A collision rolls back the entire multi-seat request. Printing uses the browser print dialog for your tickets. Reservations do not collect payments.

## Run locally

The working Python edition is in [studio](studio/). The earlier JavaScript prototype remains in the repository for reference. The Python edition is independent and uses Flask and SQLite.

From the project root with Python 3.12 installed, run the following in a virtual environment.

~~~sh
cd studio
python -m pip install -r requirements.txt
python app.py
~~~

Open [localhost](http://127.0.0.1:5012/). Enter a username of 3–32 letters, numbers, periods, underscores or hyphens and a password of at least eight characters, then choose **Create account**. Use **Sign in** on subsequent visits.

Run `python -m unittest -v` inside studio. Tests use temporary databases.

## Data and deployment

The first run creates local.sqlite3 and .session-key in studio. Keep both private. Accounts use hashed passwords and forms use session-bound CSRF tokens. Use the provided development server for local demonstrations. Public deployment would require a production server, HTTPS, rate limiting, backups and managed account recovery.
