<div align="center">

<h1>Structure Timers II</h1>

[![release](https://img.shields.io/pypi/v/aa-structuretimers?label=release)](https://pypi.org/project/aa-structuretimers/)
[![python](https://img.shields.io/pypi/pyversions/aa-structuretimers)](https://pypi.org/project/aa-structuretimers/)
[![alliance auth](https://img.shields.io/badge/alliance_auth-4.x_%7C_5.x-blue)](https://gitlab.com/allianceauth/allianceauth)
[![CI/CD](https://github.com/AllianceAuth-Apps/aa-structuretimers/actions/workflows/ci-cd.yaml/badge.svg)](https://github.com/AllianceAuth-Apps/aa-structuretimers/actions/workflows/ci-cd.yaml)
[![codecov](https://codecov.io/github/AllianceAuth-Apps/aa-structuretimers/graph/badge.svg?token=HAHvTzJj2X)](https://codecov.io/github/AllianceAuth-Apps/aa-structuretimers)

Keep track of structure timers and get notified on Discord.

**[Installation](#installation)** · **[User Guide](#user-guide)** · **[Discord](https://discord.gg/zmh52wnfvM)**

<img src="https://raw.githubusercontent.com/AllianceAuth-Apps/aa-structuretimers/main/assets/timer_list.png" width="700" alt="Structure Timers II list of current timers">
<br><br>

</div>

## Features

- **Timer board**: See all upcoming timers with countdowns and their distance from your staging system
- **Timer entry**: Create, edit and copy timers, with notes and a screenshot, e.g. of the structure's fitting
- **Restricted timers**: Limit a timer to your corporation, your alliance, or users with OPSEC clearance
- **Discord notifications**: Get notified about new timers and before timers come out, fully customizable
- **Automatic timers**: Optionally, timers are added automatically from your corporation's notifications if you use [Structures](https://github.com/AllianceAuth-Apps/aa-structures)

> [!NOTE]
> Structure Timers II is an app for [Alliance Auth](https://gitlab.com/allianceauth/allianceauth), the popular community platform for managing EVE Online groups. You need a running Alliance Auth installation to use it.

<div align="center">

**Notification on Discord**

<img src="https://raw.githubusercontent.com/AllianceAuth-Apps/aa-structuretimers/main/assets/discord_notification.png" alt="Timer notification on Discord">

</div>

### Related apps

These apps work well together with Structure Timers II:

- [Opcalendar](https://gitlab.com/paulipa/allianceauth-opcalendar): Show your timers in a calendar together with your fleet operations
- [REST API](https://forgejo.munsking.com/munsking/allianceauth-restapi): Fetch and add timers through a REST API
- [Structures](https://github.com/AllianceAuth-Apps/aa-structures): Add timers automatically from structure and moon mining notifications

## Installation

### Step 1 - Check prerequisites

Structure Timers II needs the app [django-eveuniverse](https://github.com/AllianceAuth-Apps/django-eveuniverse) to function. Please make sure it is installed before continuing.

Structure Timers II can be installed next to Alliance Auth's own Structure Timers app.

### Step 2 - Install app

Make sure you are in the virtual environment (venv) of your Alliance Auth installation. Then install the newest release from PyPI:

```bash
pip install aa-structuretimers
```

### Step 3 - Configure settings

Add `'structuretimers'` to `INSTALLED_APPS`.

Add the following lines to your `local.py` to enable the periodic tasks:

```python
CELERYBEAT_SCHEDULE["structuretimers_housekeeping"] = {
    "task": "structuretimers.tasks.housekeeping",
    "schedule": 10800,  # 3 hours
}
CELERYBEAT_SCHEDULE["structuretimers_dispatch_scheduled_notifications"] = {
    "task": "structuretimers.tasks.dispatch_scheduled_notifications",
    "schedule": 60,  # 1 minute
}
```

You can add additional settings if you want to change any defaults. See [Settings](#settings) for the full list.

### Step 4 - Finalize installation

Run migrations & copy static files:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

Restart your supervisor services for Auth.

### Step 5 - Load solar systems and structure types from ESI

Load the EVE Online map and the structure types once, so you can select them for timers. You can skip the map if you have loaded it before for another app.

```bash
python manage.py eveuniverse_load_data map
python manage.py structuretimers_load_eve
```

Please wait until the loading is complete before creating timers.

> [!TIP]
> You can monitor the progress on the Auth dashboard. As long as the task queue shows more than 0 tasks, the process is most likely still ongoing.

### Step 6 - Migrate existing timers

This step is optional. If you have used Alliance Auth's Structure Timers app before, you can migrate your pending timers:

```bash
python manage.py structuretimers_migrate_timers
```

> [!TIP]
> Migrate your timers before you set up notification rules, or you might get a notification for every migrated timer.

### Step 7 - Set up notification rules

If you want notifications on Discord, set up notification rules on the admin site. See [Notification rules](#notification-rules) for details.

### Step 8 - Set up permissions

Finally, define which users and groups have access to which parts of the app. See [Permissions](#permissions) for details.

Congratulations! You are now ready to use Structure Timers II!

## Updating

```bash
pip install -U aa-structuretimers

python manage.py migrate

python manage.py collectstatic --noinput
```

Finally restart your AA supervisor services.

> [!IMPORTANT]
> If you update from a version before 3.2.0, add the periodic task `structuretimers_dispatch_scheduled_notifications` to your `local.py` as shown in [Step 3](#step-3---configure-settings). Without it, no scheduled notifications are sent.

## User Guide

### Notification rules

Notification rules define which timers trigger a notification on Discord, when, and in which channel. You set them up on the admin site under **Structure Timers II / Notification rules**.

First add a webhook for each Discord channel under **Structure Timers II / Discord webhooks**, with a name and the webhook URL from Discord. You can check it with the action "Send test message to selected webhooks".

All enabled rules are independent from each other and are checked for every timer.

Each rule has:

- **Trigger**: Send a notification when a new timer is created, or when the remaining time of a timer reaches the scheduled time
- **Scheduled time**: For the trigger "Scheduled time reached": T - 0, 5, 10, 15, 30, 45, 60, 90 or 120 minutes
- **Webhook**: The Discord channel the notification is sent to. You can use the same webhook for several rules.
- **Ping type**: Whether to ping `@here`, `@everyone` or no one
- **Timer clauses**: Optional filters for which timers match the rule. Clauses you don't set match any timer.

These timer clauses are available:

- **Timer types, objectives, visibility, space types**: Require or exclude the selected values
- **Corporations, alliances**: Require or exclude timers created by members of the selected corporations or alliances. This is the creator of the timer, not the owner of the structure.
- **Regions**: Require or exclude timers in the selected regions
- **Is important, is OPSEC**: Match any timer, only these timers, or no such timers

Preliminary timers never trigger notifications, because they have no date yet.

Here is an example for a basic setup:

Rule | Trigger | Scheduled time | Ping type
-- | -- | -- | --
Every new timer, e.g. into a scouts channel | New timer created | - | (no ping)
Every timer shortly before it comes out, e.g. into the FC channel | Scheduled time reached | T - 45 minutes | @here

> [!WARNING]
> A rule matches OPSEC and restricted timers too. If a channel is open to more people than these timers are, exclude them with the clauses "Is opsec" and "Exclude visibility".

### Staging systems

You can define one or more staging systems on the admin site under **Structure Timers II / Staging systems**. The timer list then shows the distance in jumps and light years from the selected staging system to every timer, except for timers in wormhole space. Users can switch between staging systems on the timer list.

### Timer admin page

Staff members can see all timers on the admin site under **Structure Timers II / Timers**, including OPSEC and restricted ones. There they can:

- Send test notifications for up to 5 timers to all enabled webhooks. Restricted timers are skipped.
- Delete timers, if they have the "delete timer" permission

## Permissions

This is an overview of all permissions used by this app. Note that the first four permissions are in the "general" section.

Name | Purpose | Code
-- | -- | --
Can access this app and see timers | User can access the app and see the timers. Which timers a user sees depends on the timer's visibility and the other permissions. | `structuretimers.basic_access`
Can create new timers and edit own timers | User can create timers and edit or delete their own timers. | `structuretimers.create_timer`
Can edit and delete any timer | User can edit and delete all timers. | `structuretimers.manage_timer`
Can create and see opsec timers | User can create and see OPSEC timers. | `structuretimers.opsec_access`
Can view timer | Staff member can see all timers on the [timer admin page](#timer-admin-page) and send test notifications. | `structuretimers.view_timer`
Can delete timer | Staff member can delete timers on the timer admin page. | `structuretimers.delete_timer`

## Settings

Here is a list of available settings for this app. They can be configured by adding them to your AA settings file (`local.py`).

Note that all settings are optional and the app will use the documented default settings if they are not used.

Name | Description | Default
-- | -- | --
`STRUCTURETIMERS_DEFAULT_PAGE_LENGTH` | Default number of timers per page on the timer list. Must be one of the options in the app: 10, 25, 50, 100 or -1 for all. | `10`
`STRUCTURETIMERS_MAX_AGE_FOR_NOTIFICATIONS` | Grace period in minutes. A scheduled notification is still sent if its timer came out less than this many minutes ago, and discarded as outdated otherwise. | `15`
`STRUCTURETIMERS_NOTIFICATIONS_ENABLED` | Whether notifications for timers are scheduled at all. | `True`
`STRUCTURETIMERS_PAGING_ENABLED` | Whether the timer list is split into pages. | `True`
`STRUCTURETIMERS_TIMERS_OBSOLETE_AFTER_DAYS` | Number of days after which past timers are deleted automatically. Set to `None` to keep all timers. | `30`
`STRUCTURETIMER_NOTIFICATION_SET_AVATAR` | Whether notifications set the name and avatar of the webhook. When `False`, the webhook uses the name and avatar set on Discord. | `True`

## Management Commands

The following management commands are available to perform administrative tasks:

Name | Description
-- | --
`structuretimers_load_eve` | Load the structure types and other data from ESI that this app needs.
`structuretimers_migrate_timers` | Migrate pending timers from Alliance Auth's Structure Timers app.

> [!TIP]
> Run any command with `-h` to see all options.

## Support & Contribution

For bugs and feature requests, please open an [issue](https://github.com/AllianceAuth-Apps/aa-structuretimers/issues). For questions, join our [Discord](https://discord.gg/zmh52wnfvM) server.

Contributions are welcome! Please discuss your idea on Discord first.

## Credits

Structure Timers II started as an enhanced version of the Structure Timers app that comes with Alliance Auth. Thanks to the Alliance Auth team for providing a great starting point.

"EVE", "EVE Online", "CCP", and all related logos and images are trademarks or registered trademarks of CCP hf.
