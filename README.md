# BioBeer Calendar

BioBeer meetups on one GitHub Pages site, with calendars for Helsinki, Turku, Oulu and Tampere and a combined feed for all cities.

## Edit the schedule

Open [events.md](events.md) and click the pencil icon. A new row is a new event. For a date, time or venue change, edit the existing row and keep its **ID**. For cancellations, leave the row in place and set **Status** to `cancelled`. For a move between cities, cancel the original row and add a new row for the new city. Keep previous rows so subscriptions can keep their event history.

Commit to `main`. The **Publish BioBeer calendars** workflow builds the website and all five feeds together. If the build finds an invalid row, it reports the line in the Actions log and the previously published site stays online. Git history supplies the revision number for each event so an edit keeps the same calendar UID and updates only the event that changed.

日常维护只需要编辑 [events.md](events.md) 底部的表格。新增活动加一行，改期时保留同一个 ID，取消时把状态改为 `cancelled`。日期和时间按芬兰当地时间填写，保存到 `main` 后自动发布。

## GitHub Pages setup

1. Put these files, including `.github/workflows/pages.yml`, in the repository root on the `main` branch.
2. In **Settings → Pages**, select **GitHub Actions** as the source under **Build and deployment**.
3. In **Actions → Publish BioBeer calendars**, select **Run workflow** on `main` for the first deployment. Subsequent commits to `main` trigger deployment automatically.
4. Open the Pages URL shown on the successful deployment. Share the page so people can choose their city, or share its direct feed URL.

| Calendar | Path under the Pages URL |
| --- | --- |
| All cities | `biobeer.ics` |
| Helsinki | `biobeer-helsinki.ics` |
| Turku | `biobeer-turku.ics` |
| Oulu | `biobeer-oulu.ics` |
| Tampere | `biobeer-tampere.ics` |

The example row in `events.md` is outside the schedule table. Use the [society’s event announcements](https://bioinf.fi/pages/events.html) to confirm the published dates.

## Subscribe and get reminders

- **Apple Calendar.** Choose a city on the Pages site and tap **Subscribe on iPhone**, or use **Calendars → Add Calendar → Add Subscription Calendar** and paste the HTTPS calendar URL. Open the subscription’s info and enable **Event Alerts**. [Apple Calendar instructions](https://support.apple.com/guide/iphone/iph3d1110d4/ios).
- **Google Calendar.** Choose a city on the Pages site and copy its HTTPS calendar URL. On a computer, use **Other calendars → From URL** to subscribe. View the calendar on the phone with the same Google account. [Google Calendar instructions](https://support.google.com/calendar/answer/37100?hl=en).

Feeds include reminders 24 hours and 2 hours before confirmed events. Calendar apps choose when to fetch updates and whether to use the feed’s reminders. Use the calendar URL to subscribe so future changes can sync.

## Preview locally

With Python 3.12 and the `Europe/Helsinki` system time zone available, run:

```bash
python3 build.py --preview
python3 -m http.server 8000 --directory _site
```

Open [http://localhost:8000](http://localhost:8000). The preview uses uncommitted schedule edits and placeholder revision numbers. The GitHub Actions build reads the full history on `main`.
