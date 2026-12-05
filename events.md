# BioBeer schedule

Edit the table at the bottom of this file. Saving to `main` updates the website and all calendar subscriptions.

- Enter the **Date** as `YYYY-MM-DD` and the **Start** and **End** times as `HH:MM` in Finnish local time. If the end time is on the following day, enter the clock time on that day. Leave unknown end times and venues blank.
- Choose **Helsinki**, **Turku**, **Oulu**, or **Tampere**. A new event needs a unique **ID**, such as `hel-001`. Keep its ID when changing the time, date, or venue.
- Set **Status** to `confirmed`, `tentative`, or `cancelled`. For a cancellation, keep the row and use `cancelled`. For a move between cities, cancel the original row and add a new row for the new city.
- **Link** is optional. Paste the event's full HTTPS URL as plain text.

Example row to copy and fill in after a new event is announced:

```markdown
| hel-001 | Helsinki | 2027-01-15 | 17:00 | 20:00 | Venue name and address | confirmed | |
```

| ID | City | Date | Start | End | Venue | Status | Link |
| --- | --- | --- | --- | --- | --- | --- | --- |
| oulu-001 | Oulu | 2026-12-08 | 16:30 | | Teerenpeli, Kauppurienkatu 8 | confirmed | |
