# Changes

## 2026.71

`2026-12-23` | [7973d3784e...6e012ae987](https://github.com/OneGov/onegov-cloud/compare/7973d3784e^...6e012ae987)

### Core

##### Hardens base permission rules against newer roles like `supporter`

For a long time the assumption was that we would stick to the small
number of defined roles in the core module, but we eventually caved
and added additional roles. Some of our checks are based on the
assumption that `member` is the only restricted role with a login,
these have now been changed, so we're more consistent with how these
new roles have access to objects.

`Bugfix` | [OGC-3740](https://linear.app/onegovcloud/issue/OGC-3740) | [22ac772cdc](https://github.com/onegov/onegov-cloud/commit/22ac772cdcff5e3b0104f3890e9e06f9eae23a3b)

### Event

##### Fix missing controls when editting event in framed mode

`Bugfix` | [OGC-3735](https://linear.app/onegovcloud/issue/OGC-3735) | [74e174a4eb](https://github.com/onegov/onegov-cloud/commit/74e174a4ebd022c7dd407da8fb644cc2ba7a0977)

### Feriennet

##### Add formcode field options in feriennet settings

`Feature` | [PRO-1630](https://linear.app/projuventute/issue/PRO-1630) | [6e012ae987](https://github.com/onegov/onegov-cloud/commit/6e012ae987f82843efb353c4638722014844ad51)

### Org

##### Disables autocomplete in all forms with `HoneyPotFormExtension`

While `autocomplete="off"` seems like the more intuitive solution, there
are actually several browsers that ignore that and still perform auto-
completion if they think they recognize the field based on its name.

So the generally accepted workaround is to instead point them towards
an autocomplete source that doesn't exist.

We already applied the same workaround to some other honeypot fields.

`Bugfix` | [OGC-3765](https://linear.app/onegovcloud/issue/OGC-3765) | [c9915ad66b](https://github.com/onegov/onegov-cloud/commit/c9915ad66bfe718bc2bce120629989bc242b5036)

### Ris

##### Fix complete_url applying fallback for empty meeting links

`Feature` | [OGC-3757](https://linear.app/onegovcloud/issue/OGC-3757) | [7973d3784e](https://github.com/onegov/onegov-cloud/commit/7973d3784e89b6e13368c7f5523c3b3210a4dc26)

## 2026.70

`2026-12-22` | [366fb10e35...4c0159d0b5](https://github.com/OneGov/onegov-cloud/compare/366fb10e35^...4c0159d0b5)

### Agency

##### Allow portrait images for people

`Feature` | [OGC-3741](https://linear.app/onegovcloud/issue/OGC-3741) | [b29b7963b6](https://github.com/onegov/onegov-cloud/commit/b29b7963b613373d5477b8aa54cee1b163f15f84)

### Api

##### Surface 401 for all invalid JWT token errors

As the sentry issue shows we surfaced an 500, which is inaccurate

`Feature` | [ONEGOV-CLOUD-629](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-629) | [788a14b865](https://github.com/onegov/onegov-cloud/commit/788a14b86579df308bb5cb77ec2068f920342e59)

### Election Day

##### Adds archive search filter and municipality view tests

`Feature` | [OGC-3103](https://linear.app/onegovcloud/issue/OGC-3103) | [c532ea06b6](https://github.com/onegov/onegov-cloud/commit/c532ea06b677c8c7f5c4d31e842abce2912ca9c8)

##### Add missing expat entity ids for TG, BS and warn on unlisted ones

`Bugfix` | [OGC-3724](https://linear.app/onegovcloud/issue/OGC-3724) | [3fc4deedc7](https://github.com/onegov/onegov-cloud/commit/3fc4deedc750122d3131700a2009ae13311ecb35)

##### ECH Import to consider first name, call name and family name

Previously only call name was used for the first name, which worked for other cantons but left candidate first names empty for BS, since they deliver first name without call name.

`Bugfix` | [OGC-3763](https://linear.app/onegovcloud/issue/OGC-3763) | [1260f14b3e](https://github.com/onegov/onegov-cloud/commit/1260f14b3ee4d542a45e639b2344f6c3bcae9cc0)

### Org

##### Opening hour link smaller with icon

`Feature` | [OGC-3659](https://linear.app/onegovcloud/issue/OGC-3659) | [eaffbd3a50](https://github.com/onegov/onegov-cloud/commit/eaffbd3a508d81eac12a772bbaf68b6c667b38c0)

##### Fix regression sidebar contact information

`Bugfix` | [OGC-3748](https://linear.app/onegovcloud/issue/OGC-3748) | [366fb10e35](https://github.com/onegov/onegov-cloud/commit/366fb10e35a71512914568ef5165d09a5e98af02)

##### Removes an error log that could trigger when there isn't a problem

Within the context of the pricing scheme that emitted the error log it
was not actually possible to detect whether or not there is a problem
with the form definition, since this function can also be called with
invalid form data in the steps leading up to finalizing the reservation.

`Bugfix` | [ONEGOV-CLOUD-620](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-620) | [e2b84ed3ee](https://github.com/onegov/onegov-cloud/commit/e2b84ed3ee1c28488c9254bb52c737fe99deaa26)

##### Updates Horw pricing schemes

`Bugfix` | [OGC-3769](https://linear.app/onegovcloud/issue/OGC-3769) | [b002ba7b6e](https://github.com/onegov/onegov-cloud/commit/b002ba7b6e97e182619822bd7d093f50f9b60fa0)

##### Fixes CSS for filter forms

`Bugfix` | [5192d884db](https://github.com/onegov/onegov-cloud/commit/5192d884db54331097248de1ade05520d709cf48)

### Ris

##### Change content title for political business

`Feature` | [OGC-3764](https://linear.app/onegovcloud/issue/OGC-3764) | [3185a7ebd1](https://github.com/onegov/onegov-cloud/commit/3185a7ebd10da6bc19642c29b6fa15b90e035b77)

### Swissvotes

##### Replace Matomo with Plausible

`Feature` | [SEA-2150](https://linear.app/seantis/issue/SEA-2150) | [ba334593ad](https://github.com/onegov/onegov-cloud/commit/ba334593ad17d92c69e6815bb9f2855187404ab0)

## 2026.69

`2026-12-17` | [1dd5fd1a1f...903e5ee6ea](https://github.com/OneGov/onegov-cloud/compare/1dd5fd1a1f^...903e5ee6ea)

### Core

##### Fixes members sometimes having access to unpublished models

`Bugfix` | [OGC-3592](https://linear.app/onegovcloud/issue/OGC-3592) | [ff0fc3d783](https://github.com/onegov/onegov-cloud/commit/ff0fc3d783f3727986ddfdde0854118821463d9a)

### Event

##### Adds events to audit trail and a restore-event command.

`Feature` | [OGC-3434](https://linear.app/onegovcloud/issue/OGC-3434) | [6642c2c3b9](https://github.com/onegov/onegov-cloud/commit/6642c2c3b91ac6ca458f306061a9d157f843f9f1)

### Feriennet

##### Replace filter links with a filter form.

`Performance` | [OGC-3758](https://linear.app/onegovcloud/issue/OGC-3758) | [01df615eac](https://github.com/onegov/onegov-cloud/commit/01df615eac8c3f9aa7bcefd78796d8240aa04ab6)

### Org

##### Fixes date picker showing English month and weekday names.

The bundled jQuery datetimepicker ignores the per-instance `lang`
option and only uses the global locale set through `setLocale`, which
was never called in org or town6.

`Bugfix` | [OGC-3753](https://linear.app/onegovcloud/issue/OGC-3753) | [11c5e4d2b9](https://github.com/onegov/onegov-cloud/commit/11c5e4d2b9e8938a1eb5288a0952f219231d05ce)

##### Replaces most public filter links with a filter form

`Performance` | [OGC-3754](https://linear.app/onegovcloud/issue/OGC-3754) | [22930946e6](https://github.com/onegov/onegov-cloud/commit/22930946e663f46c86f93a2c000b70f1182db79b)

### Pas

##### Fixes attendance edits reassigning the booking to another person.

The edit form listed the people of the newest active settlement run, not
of the run the attendance belongs to. If the booked person was missing
there, the first entry was preselected: admins silently saved the
booking onto that person, commission presidents got rejected. The form
now uses the run of the attendance date, and the booked person always
stays selectable.

`Bugfix` | [NONE](#NONE) | [46fc953932](https://github.com/onegov/onegov-cloud/commit/46fc953932a395880a625311ed26b6e01f1f2445)

##### Extends the fix from OGC-3601 to all forms.

`Bugfix` | [OGC-3749](https://linear.app/onegovcloud/issue/OGC-3749) | [fb5b784316](https://github.com/onegov/onegov-cloud/commit/fb5b784316192925827894cb23d18797a643ec25)

##### Widens plenary bulk edit and sorts commission bulk edit by last name.

`Bugfix` | [OGC-3749](https://linear.app/onegovcloud/issue/OGC-3749) | [bb50f78a32](https://github.com/onegov/onegov-cloud/commit/bb50f78a3299d0b7ff6b66d46e3de1d3c4205241)

## 2026.68

`2026-12-11` | [c77c5fb2c0...026550b14a](https://github.com/OneGov/onegov-cloud/compare/c77c5fb2c0^...026550b14a)

### Core

##### Fixes linting.

Ruff changed some error code names.

`Bugfix` | [NONE](#NONE) | [c77c5fb2c0](https://github.com/onegov/onegov-cloud/commit/c77c5fb2c01fc280f8b5552ab0e196275fb8ee16)

### Election Day

##### Fix various issues around compound elections based on TG feedback

- Fix: the two candidate asserts replaced by FileImportErrors 
- real TG Grossratswahl 2024 compound test — 5 districts, interim→final progression, per-district list-vote parsing, compound completion

`Bugfix` | [OGC-3247](https://linear.app/onegovcloud/issue/OGC-3247) | [a09d6ff60c](https://github.com/onegov/onegov-cloud/commit/a09d6ff60c6d03423d9e6d5ca06c8a7c557b247f)

### Feriennet

##### Extend crawl guard to activities volunteer filter links

Apply the same mechanism as we have it for the /activities view to block non-xhr requests

`Feature` | [PRO-1637](https://linear.app/projuventute/issue/PRO-1637) | [ad1011ff8a](https://github.com/onegov/onegov-cloud/commit/ad1011ff8a7613b54364fe91c44541a273d989bf)

### Town6

##### Fix parliamentary group role assignment during import for Horw

`Bugfix` | [OGC-3707](https://linear.app/onegovcloud/issue/OGC-3707) | [d7fe772dc9](https://github.com/onegov/onegov-cloud/commit/d7fe772dc9982553a756dea4ab348f166d4be82d)

## 2026.67

`2026-12-10` | [93a29fa214...7f8e40a35c](https://github.com/OneGov/onegov-cloud/compare/93a29fa214^...7f8e40a35c)

### Core

##### Fixes `--delta` not respecting schema in with `--transfer-schema`.

`Bugfix` | [NONE](#NONE) | [c6862c2bb7](https://github.com/onegov/onegov-cloud/commit/c6862c2bb7748f713ea80db2b3c4e2e34d9f6c4c)

##### Reduces `--delta` transfer fix to the quoting regression.

Restores the original rsync filter rules and only drops the inner
quotes, which became part of the patterns when the command was
moved to `shlex.join`.

`Bugfix` | [NONE](#NONE) | [e97d56b54b](https://github.com/onegov/onegov-cloud/commit/e97d56b54b555d36c5e32f7d2d55ec8fff0b03b6)

##### Replaces `orjson` with `meteorjson`

`Bugfix` | [OGC-3730](https://linear.app/onegovcloud/issue/OGC-3730) | [22c36d49e3](https://github.com/onegov/onegov-cloud/commit/22c36d49e331e53811671d2d06fbfb705e988add)

### Election Day

##### Fixes eCH 0252 vote import crash on re-delivery under a new date

`Bugfix` | [ONEGOV-CLOUD-61S](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-61S) | [49fb01b49f](https://github.com/onegov/onegov-cloud/commit/49fb01b49fded6020a731f0341afd661e71d4ed5)

### Org

##### Downgrade plausible connection error to log entry (instead of raising)

`Feature` | [ONEGOV-CLOUD-61Q](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-61Q) | [11281341de](https://github.com/onegov/onegov-cloud/commit/11281341dee2fd9bb0a7c7eb6829888461589149)

##### Allow portrait images for persons and parliamentarians while keeping aspect ratio

Affecting RIS, PAS and People views

`Feature` | [OGC-3709](https://linear.app/onegovcloud/issue/OGC-3709) | [826f3a2e6b](https://github.com/onegov/onegov-cloud/commit/826f3a2e6b285fa3c34e0cffdd02658315f6f554)

##### Hardens ticket timeline permissions.

`Bugfix` | [OGC-3691](https://linear.app/onegovcloud/issue/OGC-3691) | [590e6cf070](https://github.com/onegov/onegov-cloud/commit/590e6cf0701ba848f24d38394e6fc16a7c0903e2)

##### Improves robustness of copying/pasting news/topics/newsletters

Previously `Editor` and `TraitInfo` only had very basic checks, based
on the assumption that only `TraitInfo` objects would ever be copied.

This assumption has later been broken, without adjusting the affected
checks. In addition the `Editor` checks were very loose and could end
up allowing weird transactions to go through.

The form validation meant that we couldn't paste invalid data, so the
missing checks were not dangerous, but they could lead to exceptions
being raised and confusing behavior.

This change also disables copying of links and iframes. While it was
possible to paste them, it was only possible in specific places and
in the places it was possible, it didn't do the right thing.

`Bugfix` | [ONEGOV-CLOUD-61P](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-61P) | [6e721dffe2](https://github.com/onegov/onegov-cloud/commit/6e721dffe27b61a0a62f4e290d9ef64903c40d18)

### Pas

##### Aligns parliamentarian checkboxes in plenary session form.

`Bugfix` | [OGC-3601](https://linear.app/onegovcloud/issue/OGC-3601) | [752ecdb840](https://github.com/onegov/onegov-cloud/commit/752ecdb8400afb759601926bce4b38d6cc38abd4)

##### Groups entries by commission in PDF "Total Alle Parteien".

`Bugfix` | [OGC-3602](https://linear.app/onegovcloud/issue/OGC-3602) | [ed883d722a](https://github.com/onegov/onegov-cloud/commit/ed883d722a2fcecd9a0d4ad7c0d90511e4e31230)

##### Checks commission membership on the meeting date for admins too.

Only bookings by commission presidents were checked against the
membership dates, so admins could still book someone after their exit
from the commission. The membership on the meeting date now applies to
everyone, in single and bulk bookings and when editing them.

`Bugfix` | [OGC-3600](https://linear.app/onegovcloud/issue/OGC-3600) | [a97ad18639](https://github.com/onegov/onegov-cloud/commit/a97ad186394eccba15a8117d4dd36a3a74850512)

### Ris

##### Adds new parliamentary roles

`Feature` | [OGC-3710](https://linear.app/onegovcloud/issue/OGC-3710) | [93a29fa214](https://github.com/onegov/onegov-cloud/commit/93a29fa21485ef8f89ffb23555fb5ca5e953e4e6)

##### Make brief minutes of political business a html field and move it from sidebar to content.

renames former chronology field of political business to brief_minutes as the translation changed.

`Feature` | [OGC-3708](https://linear.app/onegovcloud/issue/OGC-3708) | [b6f0db674b](https://github.com/onegov/onegov-cloud/commit/b6f0db674bdde4444c490d57bb3016ee94e14f5e)

### Search

##### Also catch `OperationalError` from overly complex tsquery

Postgres has been reworking how over-complex / deeply-nested tsquery input is reported (hard error → "soft" error) across minor releases:                                              
  - 17.12: operators-nested-too-deeply treated as soft errors https://www.postgresql.org/docs/release/17.12/                                                         
  - Oct 2026 (backpatch-through 16): operator-stack-overflow handled softly http://www.mail-archive.com/pgsql-committers@lists.postgresql.org/msg49514.html                        
  - 18.6: hardened tsvector/tsquery length limits (CVE-2026-14662) https://www.postgresql.org/docs/release/18.6/

`Feature` | [112b1c8254](https://github.com/onegov/onegov-cloud/commit/112b1c8254bac7d36b79e44eb4b5e0407271c211)

## 2026.66

`2026-12-04` | [97a5631e31...1eed53925c](https://github.com/OneGov/onegov-cloud/compare/97a5631e31^...1eed53925c)

### Event

##### Use intercooler filter links to stop bots from crawling

Adds a filters view that sorts the non-XHR requests out redirecting them to the bare collection view

`Feature` | [OGC-3694](https://linear.app/onegovcloud/issue/OGC-3694) | [831279dfc7](https://github.com/onegov/onegov-cloud/commit/831279dfc756807b82bcd962b99874f861d81868)

##### Remove duplicated url in href attribute for filters

`Bugfix` | [OGC-3694](https://linear.app/onegovcloud/issue/OGC-3694) | [766c89270d](https://github.com/onegov/onegov-cloud/commit/766c89270df91f1b900d4143921ccdbc41a00885)

### Org

##### Encouraging settings text for data minimization

`Feature` | [OGC-3697](https://linear.app/onegovcloud/issue/OGC-3697) | [2bd9b97456](https://github.com/onegov/onegov-cloud/commit/2bd9b974564cddd58a56065736ad37a447d8b819)

##### Admin call out upon login if no data minimization policy

`Feature` | [OGC-3695](https://linear.app/onegovcloud/issue/OGC-3695) | [2ee2605013](https://github.com/onegov/onegov-cloud/commit/2ee2605013bd28589da823b3635af47093c9f749)

##### Fixes bug when refreshing invoice items in some RSV ticket views

`Bugfix` | [OGC-3719](https://linear.app/onegovcloud/issue/OGC-3719) | [877998c154](https://github.com/onegov/onegov-cloud/commit/877998c154a045f55117357ac16ec50342ba0fdd)

##### Fixes device filter for exivo device query

`Bugfix` | [OGC-2904](https://linear.app/onegovcloud/issue/OGC-2904) | [a18c5a6acc](https://github.com/onegov/onegov-cloud/commit/a18c5a6acc2ad05d74fc1c3acc2c094521702665)

### Pas

##### Reduces duplication by extracting a function.

`Feature` | [dd6ae41b5c](https://github.com/onegov/onegov-cloud/commit/dd6ae41b5c844be26753774edb50a75c990d0608)

##### Adds sortable columns to the attendence overview.

`Feature` | [OGC-3604](https://linear.app/onegovcloud/issue/OGC-3604) | [74ffe7f052](https://github.com/onegov/onegov-cloud/commit/74ffe7f0521be68183aaa049c093cc767c17f56b)

##### Shows plenary member selection in five columns sorted by last name.

`Feature` | [OGC-3601](https://linear.app/onegovcloud/issue/OGC-3601) | [158534bf29](https://github.com/onegov/onegov-cloud/commit/158534bf29becd73d03b787d8c6d5e7075cda02b)

##### Adds Excel export of attendances for commission presidents.

`Feature` | [OGC-3610](https://linear.app/onegovcloud/issue/OGC-3610) | [02b3d389a5](https://github.com/onegov/onegov-cloud/commit/02b3d389a5009d1a16e2d5b614bbe2a971e4ec04)

##### Renames commission closure checkbox label.

Also removes the Abschluss checkbox from the plenary bulk edit form: it
was only inherited from the commission base form and has no effect, since
plenary attendances have no commission to close.

`Feature` | [OGC-3670](https://linear.app/onegovcloud/issue/OGC-3670) | [e69e141045](https://github.com/onegov/onegov-cloud/commit/e69e141045d08287898e0fbbd7589b4ef5a4a3d7)

##### Commission presidents can now book hours retroactively for members.

Commission presidents can select everyone who was a member during the
current settlement run. Members who have since left are shown with
their exit date, so they are not booked by accident.

`Feature` | [OGC-3600](https://linear.app/onegovcloud/issue/OGC-3600) | [9728296d08](https://github.com/onegov/onegov-cloud/commit/9728296d0893ae3498e775bd589b8bbc1473e59f)

##### Adds presidential substitute booking with president rate.

Admins can book a substitute of the presidency for a plenary session,
the file study of a commission or the meeting of an intercantonal
commission. The substitute has to be a commission member and replaces a
regular booking instead of being paid on top of it.

`Feature` | [OGC-3608](https://linear.app/onegovcloud/issue/OGC-3608) | [f173de7201](https://github.com/onegov/onegov-cloud/commit/f173de72014bcb0be2379890ffcd3c825ff1d654)

##### Sorts bulk attendance pdf by last name.

`Bugfix` | [OGC-3718](https://linear.app/onegovcloud/issue/OGC-3718) | [36ad320681](https://github.com/onegov/onegov-cloud/commit/36ad320681fd92d2259183e970c7ea3806a6efbb)

##### Fix failing tests [skip-ci]

`Bugfix` | [NONE](#NONE) | [7a975b1827](https://github.com/onegov/onegov-cloud/commit/7a975b1827b128bd6fd6da2d3f5347c8aadf6ebd)

### Server

##### Replaces bjoern with gunicorn

`Feature` | [OGC-3717](https://linear.app/onegovcloud/issue/OGC-3717) | [97a5631e31](https://github.com/onegov/onegov-cloud/commit/97a5631e31b2defe382128287157f079c77424ff)

##### Fixes gunicorn errors getting swallowed by default logging

With bjoern errors got printed to the output without going through
Python's logging machinery. By default we disable all existing loggers
which includes gunicorn's error logger. For now we force re-enable
the error logger, so we keep the old behavior we had with bjoern.

Longer term we should probably update our logging configuration and
re-evaluate what should show up in the logs.

`Bugfix` | [4ed53cccbe](https://github.com/onegov/onegov-cloud/commit/4ed53cccbe814383bbe081557523fe1ee6c64982)

### Ticket

##### Allow multiple file uploads on ticket notes/chats

`Feature` | [OGC-3671](https://linear.app/onegovcloud/issue/OGC-3671) | [7584fad76e](https://github.com/onegov/onegov-cloud/commit/7584fad76ec212c5c244656e1cf24037b6d05ef8)

## 2026.65

`2026-12-02` | [8418106f5c...92a98d612a](https://github.com/OneGov/onegov-cloud/compare/8418106f5c^...92a98d612a)

### Core

##### Updates to Sentry SDK v3

`Feature` | [OGC-3689](https://linear.app/onegovcloud/issue/OGC-3689) | [a0ef08132e](https://github.com/onegov/onegov-cloud/commit/a0ef08132ebc9d78435ef8a869d7a08b993f5df6)

### Directory

##### Adds link back from entry to directory

`Feature` | [OGC-3679](https://linear.app/onegovcloud/issue/OGC-3679) | [7a03134222](https://github.com/onegov/onegov-cloud/commit/7a031342221733ff1e12b77f9f28a63c4240688b)

##### Adds contact information option for entire directory

Makes use of `ContactExtension` used for pages/news and resources

`Feature` | [OGC-3680](https://linear.app/onegovcloud/issue/OGC-3680) | [405d758fe2](https://github.com/onegov/onegov-cloud/commit/405d758fe2e0e2d86d39b919eb965cac86142623)

##### Photo album in directories

`Feature` | [OGC-3624](https://linear.app/onegovcloud/issue/OGC-3624) | [bb90d5ea3c](https://github.com/onegov/onegov-cloud/commit/bb90d5ea3c7fa82f17b558ae6dbe63b8b05d1ce5)

##### Fix rendering in accordion mode

`Bugfix` | [OGC-3625](https://linear.app/onegovcloud/issue/OGC-3625) | [8fb3253e30](https://github.com/onegov/onegov-cloud/commit/8fb3253e3045432a4824a757e141de3a9edbf0b7)

### Event

##### Adds --include-imported-source argument to fetch

Makes it possible to import a subset of already imported events.

`Feature` | [OGC-3616](https://linear.app/onegovcloud/issue/OGC-3616) | [9c4023a4ac](https://github.com/onegov/onegov-cloud/commit/9c4023a4ac53d7fbb2ba7f95be26a135a21f3035)

##### Removes namspace from source for fetched events

`Bugfix` | [OGC-3635](https://linear.app/onegovcloud/issue/OGC-3635) | [d86c7acbf1](https://github.com/onegov/onegov-cloud/commit/d86c7acbf1ca79f4a00ea8a1313c862ff5d65d3f)

### Feriennet

##### Revokes sessions when deleting a user.

Deleted organisers could keep using their existing sessions. The
`onegov-user delete` command had the same gap.

`Bugfix` | [PRO-1623](https://linear.app/projuventute/issue/PRO-1623) | [5da242b311](https://github.com/onegov/onegov-cloud/commit/5da242b3118c0378b9a74887a79e7b83b5b13944)

##### Removes private organiser details from activity search.

Emergency contact, bank account and beneficiary of the organiser were
part of the public activity index, so anonymous searches could probe
them.

`Bugfix` | [PRO-1623](https://linear.app/projuventute/issue/PRO-1623) | [409770c98a](https://github.com/onegov/onegov-cloud/commit/409770c98a1ea68d0cb5e1a34d710f50e946daf0)

##### Restricts group invites to the invite's occasion.

Bookings of other occasions could join a group, through the invite or a
foreign group code on booking, which affected another family's matching
score and broke the invite page.

`Bugfix` | [PRO-1623](https://linear.app/projuventute/issue/PRO-1623) | [c29bc6f701](https://github.com/onegov/onegov-cloud/commit/c29bc6f701c829d631a3e305aed31aa8a389ff8b)

##### Validates volunteer cart entries.

Needs could be added to the volunteer cart and submitted by their id,
even if the feature was disabled, the activity hidden, the period
archived or signups closed. Cart entries now follow the same rules as
the public volunteer listing.

`Bugfix` | [PRO-1623](https://linear.app/projuventute/issue/PRO-1623) | [69953d1fbb](https://github.com/onegov/onegov-cloud/commit/69953d1fbb6494ff768e04cb9c7aec1ff00bb413)

##### Hides private content from organisers in the API.

The API collections treated editors as unrestricted by role name, but
in Feriennet editors are organisers without access to private content.
Collections now follow the app's manager/member policy and skip items
that aren't visible, like the single item view already did.



* marks flaky test

`Bugfix` | [PRO-1634](https://linear.app/projuventute/issue/PRO-1634) | [8cfe014a3f](https://github.com/onegov/onegov-cloud/commit/8cfe014a3f9bd4b337b1712386782f4ec0ffa913)

##### Restricts organisers on inherited ticket and payment rules.

The model-specific permission rules inherited from org took precedence
over the editor restriction, giving organisers access to all tickets.
The inherited org payment views were reachable as well. However, these 
are not feriennet's payments: feriennet bills through its own invoices
(`BookingPeriodInvoice`), so the org /payments page is unused. It is not
URL. Ticket details are now admin-only.

`Bugfix` | [PRO-1633](https://linear.app/projuventute/issue/PRO-1633) | [4cd59aeb75](https://github.com/onegov/onegov-cloud/commit/4cd59aeb75d596ff2f61a13b3e0be396e6785dec)

### Form

##### Fix skipped translation of error messages for UploadMultipleWidget

`Bugfix` | [NONE](#NONE) | [6cf317babb](https://github.com/onegov/onegov-cloud/commit/6cf317babb1e8005f43fcbd3b764e4e0c274b061)

##### Fixes regression in form display of non-str valued choices

`Bugfix` | [0376d08c3a](https://github.com/onegov/onegov-cloud/commit/0376d08c3a83cc4a2ba019a0bd537a1f00aa9060)

### Org

##### Cli import for ogi-scraper data (people, directories, news)

`Feature` | [OGC-3441](https://linear.app/onegovcloud/issue/OGC-3441) | [fa81f7df3c](https://github.com/onegov/onegov-cloud/commit/fa81f7df3cb58be6a40d2dbdaab5a56db96c42da)

##### Switches dormakaba integration from exivo API to resivo API

There is no automated migration of old visits/components/credentials
the integration will need to be reconfigured and components re-linked
afterwards visits/authorizations can be recreated for all future
reservations using a CLI command.

`Feature` | [OGC-2904](https://linear.app/onegovcloud/issue/OGC-2904) | [9be469e655](https://github.com/onegov/onegov-cloud/commit/9be469e65509b7eee1dee7d0638cbe4e9b35ba7d)

##### Fixes some edge-cases when creating/editing availability periods

`Bugfix` | [ONEGOV-CLOUD-61H](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-61H) | [aa5737ffb7](https://github.com/onegov/onegov-cloud/commit/aa5737ffb7b7eac9b07853e3cbfac3aba7c73778)

### Pas

##### Shows a warning if personnel number doesn't exist.

`Feature` | [bd0219c9e4](https://github.com/onegov/onegov-cloud/commit/bd0219c9e42d854ddbf6546bbb0c6c199f9b0aec)

##### Adds opt-out setting for Abschluss notifications.

Admins can be deselected under PAS Einstellungen to stop receiving the
Abschluss e-mail. Everyone else, including newly added admins, keeps
receiving it.

`Feature` | [OGC-3477](https://linear.app/onegovcloud/issue/OGC-3477) | [c960c8e6e8](https://github.com/onegov/onegov-cloud/commit/c960c8e6e839ea61a8402dc3c346b5fb69ef3f53)

##### Import parliamentarian phone numbers from KUB.

The KUB import never read phone numbers, so the private, mobile and
business phone fields stayed empty for all parliamentarians.

The numbers are now taken from `phoneNumbers` in the `people/<uuid>`
response, which the custom data pass already fetches. They are mapped
by category text; the default number wins within the same field.
The `primaryPhoneNumber` on memberships is ignored on purpose, as it
belongs to the membership context, not the person.

`Bugfix` | [OGC-3699](https://linear.app/onegovcloud/issue/OGC-3699) | [6fd01e8cbe](https://github.com/onegov/onegov-cloud/commit/6fd01e8cbe03a84304676ed6d30cfcebc1d8fed4)

##### Updates logic for sync due to change in kub.

`Bugfix` | [OGC-3701](https://linear.app/onegovcloud/issue/OGC-3701) | [0f7c606426](https://github.com/onegov/onegov-cloud/commit/0f7c606426af9c1b7eea0cb289d86903edbb0a7f)

### Reservation

##### Adds additional setting for allocations

Reservations on allocations that are not partly available will always
span the entire allocation, which conceptually is what they should do,
but in some cases you still want to allow customers to arrive later and
depart earlier than the entire time slot.

There is now an additional sub-setting for allowing reservations times
on non partly-available allocations to be adjusted by customers, so they
can signal when they actually will be there, without letting other
customers reserve the rest of the time slot.

`Feature` | [OGC-3562](https://linear.app/onegovcloud/issue/OGC-3562) | [4a3f581330](https://github.com/onegov/onegov-cloud/commit/4a3f5813309165a29b9ecc7f71e0547cac3c14d3)

### Ticket

##### Show resource title on ticket

`Feature` | [OGC-3564](https://linear.app/onegovcloud/issue/OGC-3564) | [60feee6801](https://github.com/onegov/onegov-cloud/commit/60feee680139b36430de3171cba54876fab6d1ab)

### Town6

##### Remove Chat

`Bugfix` | [OGC-3620](https://linear.app/onegovcloud/issue/OGC-3620) | [9299c1e6db](https://github.com/onegov/onegov-cloud/commit/9299c1e6db823e106036ffcb4bf236b3780029a2)

## 2026.64

`2026-11-26` | [19a771a43e...991f29bf97](https://github.com/OneGov/onegov-cloud/compare/19a771a43e^...991f29bf97)

### Core

##### Increase test coverage [skip-ci]

`Feature` | [NONE](#NONE) | [aaa8f1c264](https://github.com/onegov/onegov-cloud/commit/aaa8f1c2642de559e41a3ae6e04595f4cc8aff4c)

##### Removes bcrypt version pin

The version pin is no longer necessary as of the latest passlib version

`Bugfix` | [OGC-2659](https://linear.app/onegovcloud/issue/OGC-2659) | [ce75576777](https://github.com/onegov/onegov-cloud/commit/ce7557677769078194ff3b527125d9837f5120e2)

##### Adjust tests to babel 2.19 (CLDR 49) group separator

`Fix` | [NONE](#NONE) | [acbb5d31da](https://github.com/onegov/onegov-cloud/commit/acbb5d31da80deead2c99a939e5b4a042dc815b0)

### Feriennet

##### Surface qrbill beneficiary error when saving settings

Checking the beneficiary address on save avoids errors when the QR bill is generated later.

`Bugfix` | [ONEGOV-CLOUD-615](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-615) | [b968c359cd](https://github.com/onegov/onegov-cloud/commit/b968c359cd8f581630c310ce10a3c56f46fee046)

### Org

##### Make in-directory search available to org/town6

Promotes Winterthur's per-directory inline search to a general org feature

`Feature` | [OGC-3458](https://linear.app/onegovcloud/issue/OGC-3458) | [f76f9406dd](https://github.com/onegov/onegov-cloud/commit/f76f9406ddad45fc4979975ac48862ac553d1443)

##### Adds remaining pricing schemes for Horw

This also fixes some robustness issues when multiple pricing schemes
are enabled at the same time.

`Feature` | [OGC-3193](https://linear.app/onegovcloud/issue/OGC-3193) | [03cfc8fcd6](https://github.com/onegov/onegov-cloud/commit/03cfc8fcd65ee208ecb1719145c1bb458217de55)

##### Includes reservation blockers in occupancy iCal subscription

`Feature` | [OGC-3674](https://linear.app/onegovcloud/issue/OGC-3674) | [aa0587bfe2](https://github.com/onegov/onegov-cloud/commit/aa0587bfe2ca42f275fbe6e109a23e5027e9a6a5)

##### Fixes potential crash in find-your-spot internal reservations

`Bugfix` | [ONEGOV-CLOUD-613](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-613) | [312dabb430](https://github.com/onegov/onegov-cloud/commit/312dabb4305582b3e725604c36260065641db15f)

### Pas

##### Adds more tests complex form submissions.

`Bugfix` | [9fb970ed4d](https://github.com/onegov/onegov-cloud/commit/9fb970ed4d9ce634a8eebd9d175d3e91ce40bb97)

### Reservation

##### Fixes handling of blocking allocations with quotas > 1

`Bugfix` | [OGC-3658](https://linear.app/onegovcloud/issue/OGC-3658) | [d38703b98e](https://github.com/onegov/onegov-cloud/commit/d38703b98ed9fcecfa209ce1c0cc89cdc5daf27d)

## 2026.63

`2026-11-23` | [9febe046e8...088fbebf8a](https://github.com/OneGov/onegov-cloud/compare/9febe046e8^...088fbebf8a)

### Core

##### Set users.data when adding admins on transfer

Since the SQLAlchemy 2.0 upgrade, users.data is created as NOT NULL in
new schemas, while older schemas still allow NULL. The admin INSERT of
`transfer --add-admins` omitted the column and failed on newer schemas
such as onegov_town6-horw.

`Other` | [9febe046e8](https://github.com/onegov/onegov-cloud/commit/9febe046e8ba6a2cf52a109df34e52e2ed89eef9)

### Election-Day

##### Improves error message for CSV with too few values on a line.

`Feature` | [06d340f92c](https://github.com/onegov/onegov-cloud/commit/06d340f92ce0abad8b00b4227fa76ee547c66140)

### Org

##### Fix exc shadowing `webob.exc` in `accept_reservation`.

`Bugfix` | [3c0b20fd0e](https://github.com/onegov/onegov-cloud/commit/3c0b20fd0e9f57e022625cbb626254fce994b720)

### Ris

##### Fix import of second archive failing on missing participant.

connect_relationships() relinked participants for every business in
the database, but only knew the people of the archive being imported.
Importing the pre-2010 archive after the 2010+ one therefore failed on
historical people referenced by already imported businesses.

Restrict participant linking to the businesses of the current archive;
businesses from earlier imports keep their participants.

`Bugfix` | [OGC-3523](https://linear.app/onegovcloud/issue/OGC-3523) | [78f1dbf53c](https://github.com/onegov/onegov-cloud/commit/78f1dbf53c7e8264e65e1b7eb8c4f38f7f533498)

## 2026.62

`2026-11-19` | [8c4adac7ea...68aafb7caf](https://github.com/OneGov/onegov-cloud/compare/8c4adac7ea^...68aafb7caf)

### Feriennet

##### Add option to disable sharing contact data

Option for admins to disable contact sharing altogether
    Text changes
    Move contact sharing option up on userprofile

`Feature` | [PRO-1616](https://linear.app/projuventute/issue/PRO-1616) | [8c4adac7ea](https://github.com/onegov/onegov-cloud/commit/8c4adac7eafdd5ecb47fd69e225f0967948f9a4d)

## 2026.61

`2026-11-19` | [340e1f06aa...d1b3eb2dad](https://github.com/OneGov/onegov-cloud/compare/340e1f06aa^...d1b3eb2dad)

### Feriennet

##### Accept TOS once per period

Users need to confirm once per period, that they agree to the TOS

`Feature` | [PRO-1493](https://linear.app/projuventute/issue/PRO-1493) | [0e61805214](https://github.com/onegov/onegov-cloud/commit/0e61805214866a937951cd950fe60d648852e102)

##### Generates QR-bills with structured creditor address.

Banks reject the combined address type 'K' since the QR-bill
Implementation Guidelines v2.3 (valid from 21 November 2025, chapter
4.2.2). The Feriennet beneficiary setting is now parsed into street,
postcode and city, so the QR code uses address type 'S'. The
Translator Directory QR-bills are switched to the structured address
as well.

https://www.six-group.com/dam/download/banking-services/standardization/qr-bill/ig-qr-bill-v2.3-en.pdf

`Bugfix` | [PRO-1628](https://linear.app/projuventute/issue/PRO-1628) | [8c949f1362](https://github.com/onegov/onegov-cloud/commit/8c949f136201b3dc7ad8304c35710cc4fe134e23)

### Town6

##### Change form of parliamentarian image

`Feature` | [OGC-3469](https://linear.app/onegovcloud/issue/OGC-3469) | [340e1f06aa](https://github.com/onegov/onegov-cloud/commit/340e1f06aac5fa3ff9f82415d51441a9bb36810e)

## 2026.60

`2026-11-18` | [596eb662b3...06ebadc552](https://github.com/OneGov/onegov-cloud/compare/596eb662b3^...06ebadc552)

### Core

##### Add audit trail for user table as well.

`Feature` | [OGC-3548](https://linear.app/onegovcloud/issue/OGC-3548) | [e9e960bd44](https://github.com/onegov/onegov-cloud/commit/e9e960bd44c0fed470288d955899ae327b1cb4f7)

### Ris

##### Prepare for horw data import.

`Feature` | [OGC-3260](https://linear.app/onegovcloud/issue/OGC-3260) | [f2d7a8c42a](https://github.com/onegov/onegov-cloud/commit/f2d7a8c42ad1fd33eb5683c101663da61e94ed36)

### Winterthur

##### Adds redirect URL argument to directories.

`Feature` | [OGC-3571](https://linear.app/onegovcloud/issue/OGC-3571) | [762e054148](https://github.com/onegov/onegov-cloud/commit/762e054148e8d66a5e58119f786d225ace1584c0)

## 2026.59

`2026-11-13` | [b47395ebbc...b8c190078b](https://github.com/OneGov/onegov-cloud/compare/b47395ebbc^...b8c190078b)

### Feriennet

##### Details Volunteer Activity

Display the need descriptions in the volunteer view

`Feature` | [PRO-1535](https://linear.app/projuventute/issue/PRO-1535) | [b47395ebbc](https://github.com/onegov/onegov-cloud/commit/b47395ebbcd985545aebe0c5effe787438bde263)

### Town6

##### Rename "export" button

`Bugfix` | [OGC-3590](https://linear.app/onegovcloud/issue/OGC-3590) | [9eea50fda7](https://github.com/onegov/onegov-cloud/commit/9eea50fda7a934b90d407ff0f1b908e8cc694012)

### Winterthur

##### Move filter to top of directories and events

`Bugfix` | [OGC-3543](https://linear.app/onegovcloud/issue/OGC-3543) | [3ca158d606](https://github.com/onegov/onegov-cloud/commit/3ca158d606396302b4fbde7b72f7dd22a6d9c29d)

## 2026.58

`2026-11-09` | [eb8b62d5f8...d67bd20c05](https://github.com/OneGov/onegov-cloud/compare/eb8b62d5f8^...d67bd20c05)

### Agency

##### Changes `Cache-Control` for people export from public to private

`Bugfix` | [OGC-3617](https://linear.app/onegovcloud/issue/OGC-3617) | [df52bf8994](https://github.com/onegov/onegov-cloud/commit/df52bf89947510e5297d2ca1f31a0b6df641de0b)

### Org

##### Avoids race condition between user deactivation and 2FA

If a user was deactivated while a two-step 2FA authentication was in
progress, it was possible for them to complete the login. Even though
deactivation was supposed to ensure all sessions were immediately
terminated and no future logins were possible.

`Bugfix` | [OGC-3617](https://linear.app/onegovcloud/issue/OGC-3617) | [eb8b62d5f8](https://github.com/onegov/onegov-cloud/commit/eb8b62d5f8dafcf3494b34e0e11f8ee554e2b923)

##### Fixes failed API file uploads potentially not getting rolled back

`Bugfix` | [OGC-3617](https://linear.app/onegovcloud/issue/OGC-3617) | [b7918b12cf](https://github.com/onegov/onegov-cloud/commit/b7918b12cf359d33e45723e55b7661f6ed87f400)

##### Fixes occupancy fields for blocking resources in occupancy view

Previously all reservations would be using the occupancy fields from the
resource that's currently being viewed, not the resource tied to the
specific reservation. In most cases this was probably fine, since most
related resources will share the same configuration here, but it's still
better to be just as robust here, as we are with the iCal export.

`Bugfix` | [52f333f73d](https://github.com/onegov/onegov-cloud/commit/52f333f73da849a394bd66acb41b11440f907a90)

### Pas

##### Add bulk file studies

`Feature` | [OGC-3606](https://linear.app/onegovcloud/issue/OGC-3606) | [a640025e6f](https://github.com/onegov/onegov-cloud/commit/a640025e6fe68ddb731e32da4cba7248a7d3c18f)

### User

##### Ensures all sessions get logged out after a password reset

`Bugfix` | [OGC-3617](https://linear.app/onegovcloud/issue/OGC-3617) | [ba2c685cfb](https://github.com/onegov/onegov-cloud/commit/ba2c685cfbd075c1b5edfad3607e7fe690f3e74b)

## 2026.57

`2026-11-04` | [2717e89354...9405a40966](https://github.com/OneGov/onegov-cloud/compare/2717e89354^...9405a40966)

### Core

##### Upgrades to WTForms 3.3

`Feature` | [OGC-3589](https://linear.app/onegovcloud/issue/OGC-3589) | [aaa985a81e](https://github.com/onegov/onegov-cloud/commit/aaa985a81ea017c66fd124fd5c1e3c1698e0a97c)

### Feriennet

##### Add info in matching for organizer children

Add a description for what counts as an organizer.

`Feature` | [OGC-1535](https://linear.app/onegovcloud/issue/OGC-1535) | [e31d0ff3d7](https://github.com/onegov/onegov-cloud/commit/e31d0ff3d7adb9d1b1b6eaf2519e603f3a827a8a)

##### Ensures billing reset deletes the invoice items

This also enforces that none of the invoice items have been paid for

`Bugfix` | [ONEGOV-CLOUD-60N](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-60N) | [28005eff73](https://github.com/onegov/onegov-cloud/commit/28005eff73b616a9d9c19cdbb521512bde8df6a3)

### Org

##### Ensures the formcode input is required on directory definitions

The old implementation was implicitly required, through the formcode
validator, which required an explicit `Optional` in order to make the
field optional. The new `FormcodeField` can be optional without this
validator.

`Bugfix` | [ONEGOV-CLOUD-60Q](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-60Q) | [e51b72d214](https://github.com/onegov/onegov-cloud/commit/e51b72d21480f93e5e01392c09733d748b0c7489)

##### Adds rel=newfollow attribute to (tag) event and directory filters

Filters as links creates a crawl trap as crawlers follow all filter
combination links.

`Bugfix` | [SEA-2017](https://linear.app/seantis/issue/SEA-2017) | [7d6e883be8](https://github.com/onegov/onegov-cloud/commit/7d6e883be8804256c3d5b5b9a9a17aaf4d5f3763)

##### Excludes mTAN protected entries from public directory exports

This also makes sure that the file is only stored to the browser's
private cache for logged in users.

`Bugfix` | [OGC-3618](https://linear.app/onegovcloud/issue/OGC-3618) | [6ba2b3fc56](https://github.com/onegov/onegov-cloud/commit/6ba2b3fc567cd4b1ba5580db23094fed1ced886e)

## 2026.56

`2026-11-02` | [d8f88bbe95...bb467b21d6](https://github.com/OneGov/onegov-cloud/compare/d8f88bbe95^...bb467b21d6)

### Election-Day

##### Avoids error with multiple elections with the same SortGeschaeft id.

`Bugfix` | [OGC-3596](https://linear.app/onegovcloud/issue/OGC-3596) | [433ec7de3e](https://github.com/onegov/onegov-cloud/commit/433ec7de3e2e87813975a5bc9cbb92571eb0e8b2)

### Gis

##### Restrict Mapbox token injection to HTML responses.

Previously, whenever a Mapbox token was configured, it
scanned every response body for `<body>`, including pdf
files. In some rare cases I had pdfs that might contain
such a `<body>` tag, causing the response body to be
modified and the resulting PDF to become
unreadable.

`Bugfix` | [OGC-3615](https://linear.app/onegovcloud/issue/OGC-3615) | [d85482cb41](https://github.com/onegov/onegov-cloud/commit/d85482cb4196b898ba8a8e3147ced59eb90dc55b)

### Org

##### Turn allocations yellow as soon as there are any reserved segments

`Feature` | [OGC-3556](https://linear.app/onegovcloud/issue/OGC-3556) | [ed6f6abbea](https://github.com/onegov/onegov-cloud/commit/ed6f6abbea060e6323fa391d9f5b015a3e1bac65)

##### Adds import cli for horw laws.

`Feature` | [OGC-3459](https://linear.app/onegovcloud/issue/OGC-3459) | [d807bc62c4](https://github.com/onegov/onegov-cloud/commit/d807bc62c486329939d8168a5841ce7ddeeff8d4)

##### Changes date format in export.

`Feature` | [OGC-3572](https://linear.app/onegovcloud/issue/OGC-3572) | [9c8e403daf](https://github.com/onegov/onegov-cloud/commit/9c8e403daf2d3273520e54382216e60884083736)

##### Allows availability periods to be extended on a specific date (#2764)

`Feature` | [OGC-3567](https://linear.app/onegovcloud/issue/OGC-3567) | [836b1d242d](https://github.com/onegov/onegov-cloud/commit/836b1d242d802802b0a4cd9011852d8a9a191fdd)

##### Show opening hours link in sidebar.

`Feature` | [OGC-3427](https://linear.app/onegovcloud/issue/OGC-3427) | [6bd08da8b7](https://github.com/onegov/onegov-cloud/commit/6bd08da8b7672752b4750dbfd524d567510894fc)

##### Be more robust in export if no event url exists.

`Bugfix` | [OGC-3569](https://linear.app/onegovcloud/issue/OGC-3569) | [30d130011e](https://github.com/onegov/onegov-cloud/commit/30d130011ec302c315ab9dd1f4df6194af312b10)

### Pas

##### Download all single parliamentarian pdfs concatenated.

`Feature` | [OGC-3599](https://linear.app/onegovcloud/issue/OGC-3599) | [c46f74b232](https://github.com/onegov/onegov-cloud/commit/c46f74b232607fe2eb7701828858cb5c9f11eee2)

##### Changes column in export according to requirement.

`Feature` | [OGC-3607](https://linear.app/onegovcloud/issue/OGC-3607) | [58fad88997](https://github.com/onegov/onegov-cloud/commit/58fad88997142a908083f90c4a6bd3b8818b23cb)

##### Close for all members if commission closed.

`Feature` | [OGC-3605](https://linear.app/onegovcloud/issue/OGC-3605) | [c749f93b72](https://github.com/onegov/onegov-cloud/commit/c749f93b72eff9964f7fedae440808cbd2e14a49)

##### Additional pdf for each bulk attendance.

`Feature` | [OGC-3598](https://linear.app/onegovcloud/issue/OGC-3598) | [220fa48105](https://github.com/onegov/onegov-cloud/commit/220fa48105b37c80bc77c80440cd3563cb86c34e)

##### Shows who recorded attendance.

`Feature` | [OGC-3597](https://linear.app/onegovcloud/issue/OGC-3597) | [0adef34fe4](https://github.com/onegov/onegov-cloud/commit/0adef34fe45d64d34f8f52286aacf6439bd5a6b2)

##### Excludes zero-duration atttendances from pdf.

`Bugfix` | [OGC-3609](https://linear.app/onegovcloud/issue/OGC-3609) | [bb5b810def](https://github.com/onegov/onegov-cloud/commit/bb5b810def28d9171cf4cabe7ccf6a6ba8b7ba88)

##### Allow commission presidents to edit attendance before closure.

`Bugfix` | [OGC-3603](https://linear.app/onegovcloud/issue/OGC-3603) | [2d0c3f99ba](https://github.com/onegov/onegov-cloud/commit/2d0c3f99ba42ce3587edcbad53c355e5242b2eae)

## 2026.55

`2026-10-28` | [8105c0efd6...ba046ccdbe](https://github.com/OneGov/onegov-cloud/compare/8105c0efd6^...ba046ccdbe)

### Event

##### Show all configured tags in API

`Feature` | [OGC-3472](https://linear.app/onegovcloud/issue/OGC-3472) | [1e02c1f1f2](https://github.com/onegov/onegov-cloud/commit/1e02c1f1f2897e90b794b10138150de6eca0e937)

##### Gracefully handles events without schedules in Minasa import

`Bugfix` | [ONEGOV-CLOUD-60J](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-60J) | [6bd7dc87bf](https://github.com/onegov/onegov-cloud/commit/6bd7dc87bfa0c3e82e6b83cddb344fec6e9a3e1c)

### Feriennet

##### Merge blocked and denied occasions in booking view

Merge states and remove explanation to avoid confusion why a booking wasn't accepted.

`Feature` | [PRO-1564](https://linear.app/projuventute/issue/PRO-1564) | [8105c0efd6](https://github.com/onegov/onegov-cloud/commit/8105c0efd6ab9c013f1388414ebada329d1553ea)

##### Merge blocked and denied occasions in booking view

Merge states and remove explanation to avoid confusion why a booking wasn't accepted.

`Feature` | [PRO-1564](https://linear.app/projuventute/issue/PRO-1564) | [761f6afbb5](https://github.com/onegov/onegov-cloud/commit/761f6afbb5ed099aeafbc7db3eed99ad0f388023)

### Org

##### Allows editing imported events (#2747)

`Feature` | [OGC-3467](https://linear.app/onegovcloud/issue/OGC-3467) | [f4e8f21b1e](https://github.com/onegov/onegov-cloud/commit/f4e8f21b1eaa341a6cfefb4986a3f7df1b002cc7)

##### Fixes rare race condition in cache eviction for mTAN accesses

`Bugfix` | [ONEGOV-CLOUD-60M](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-60M) | [ba73737770](https://github.com/onegov/onegov-cloud/commit/ba73737770f9c7ca822a7681d7ab616a9b7c4c14)

##### Fixes `fix-custom-event-tags` not applying to past occurrences

`Bugfix` | [OGC-3332](https://linear.app/onegovcloud/issue/OGC-3332) | [050cfa9b5a](https://github.com/onegov/onegov-cloud/commit/050cfa9b5af2dbde7c9fddeaa860f836e4a684b2)

##### Attempts to prevent Excel error message in export.

`Bugfix` | [OGC-3569](https://linear.app/onegovcloud/issue/OGC-3569) | [3398d057df](https://github.com/onegov/onegov-cloud/commit/3398d057df1fe397d4d93030cda5027da1017cf2)

### Reservation

##### Adds a virtual resource for every real resource

This allows us to have two layers of allocations, where reservations
still block each other, but the allocations themselves do not. This
works exactly the same as parent/child resources work.

This second layer is intended for internal reservations, where
availability is essentially unrestricted apart from any time spans that
have already been reserved, so full-day partly available allocations
are created on-demand, rather than explicitly managed.

`Feature` | [OGC-3386](https://linear.app/onegovcloud/issue/OGC-3386) | [e3fa6c95cd](https://github.com/onegov/onegov-cloud/commit/e3fa6c95cdae3d215b7076ccf070866031531af5)

## 2026.54

`2026-10-26` | [de9f9d7cea...9ebecc79c1](https://github.com/OneGov/onegov-cloud/compare/de9f9d7cea^...9ebecc79c1)

### Core

##### Fixes `UpgradeContext.update_enum_columns`

`Bugfix` | [de9f9d7cea](https://github.com/onegov/onegov-cloud/commit/de9f9d7cea9c65097d003d35ce60a2968cc6dbc9)

### Election-Day

##### Fixes flaky PDF generator test

`Other` | [fa6921c5be](https://github.com/onegov/onegov-cloud/commit/fa6921c5be4986b971195f8a8983688ff7897d52)

### Ris

##### Fixes view permissions.

`Bugfix` | [SEA-2102](https://linear.app/seantis/issue/SEA-2102) | [c3ea97510d](https://github.com/onegov/onegov-cloud/commit/c3ea97510d0106c4a58f22b79eafb36d81fa8e17)

### Winterthur

##### Filters winterthur

Shows filters in winterthur in the sidebar for occurrences

`Feature` | [OGC-3543](https://linear.app/onegovcloud/issue/OGC-3543) | [6b04937900](https://github.com/onegov/onegov-cloud/commit/6b049379004deddc64fac60c0194816fbf168608)

## 2026.53

`2026-10-23` | [751e7a245d...c2e4c36d7f](https://github.com/OneGov/onegov-cloud/compare/751e7a245d^...c2e4c36d7f)

### Api

##### Null sources

Filtering for sources and locations with 'null' is now possible

`Feature` | [OGC-3473](https://linear.app/onegovcloud/issue/OGC-3473) | [e7c570fe39](https://github.com/onegov/onegov-cloud/commit/e7c570fe392ab91462f17b16ff7043c5bd18debd)

### Core

##### Upgrades to SQLAlchemy 2.1

`Feature` | [OGC-3559](https://linear.app/onegovcloud/issue/OGC-3559) | [fb36f99ecb](https://github.com/onegov/onegov-cloud/commit/fb36f99ecb18cb819e2d2c9d43f760582ed188c9)

##### Replaces flaky `UpgradeContext.update_enum_values`

This helper method was not very reliable and caused some upgrades to
fail on occasion. We replaced it with a new method that uses a different
strategy, instead of altering the enum type in-place, we instead first
convert the affected columns to text, drop the old type, re-create the

`Bugfix` | [751e7a245d](https://github.com/onegov/onegov-cloud/commit/751e7a245d1563e0fd862cfb43c0e6d968ff474a)

### Directory

##### Allows to change a single file upload field to multiple.

`Feature` | [OGC-3516](https://linear.app/onegovcloud/issue/OGC-3516) | [a4cf36bb85](https://github.com/onegov/onegov-cloud/commit/a4cf36bb85b746c5662d17b84daddb262c177664)

### Onboarding

##### Avoids crash when submitting an empty town name

`Bugfix` | [ONEGOV-CLOUD-606](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-606) | [fb07db59c6](https://github.com/onegov/onegov-cloud/commit/fb07db59c62052fc8faf6c2945e3ccf3e41189f7)

### Org

##### Shows a word diff instead in audit trail changed text.

`Feature` | [OGC-3553](https://linear.app/onegovcloud/issue/OGC-3553) | [ba87b13bab](https://github.com/onegov/onegov-cloud/commit/ba87b13bab3e0efe4d4976cba496cd15108f5e8e)

##### Add checkbox to show/hide people's photos per page.

`Feature` | [OGC-3547](https://linear.app/onegovcloud/issue/OGC-3547) | [b5d612db17](https://github.com/onegov/onegov-cloud/commit/b5d612db1728f596343b6bb8f62990653f0d0c73)

##### Adds test for requirement.

`Feature` | [OGC-3360](https://linear.app/onegovcloud/issue/OGC-3360) | [26daf1e8ef](https://github.com/onegov/onegov-cloud/commit/26daf1e8ef389aeecfe95cb92da3493ce6417e3f)

##### Reject person moves with people that are no longer linked

With concurrent updates a stale edit form may contain entries for people
that have already been removed, when attempting to move such an entry a
`KeyError` will be raised in `get_person_function_by_id`. Instead we
want to return a HTTP 400 error, signaling to the client that the
request failed due to the provided path variables.

`Bugfix` | [ONEGOV-CLOUD-607](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-607) | [cc1303505e](https://github.com/onegov/onegov-cloud/commit/cc1303505ecc179d7b3372c8516afa13b363986c)

##### Reload list of linked persons if state is invalid.

Builds on the primary fix introduced in cc1303505e.

`Bugfix` | [OGC-3546](https://linear.app/onegovcloud/issue/OGC-3546) | [43a3f9ee9c](https://github.com/onegov/onegov-cloud/commit/43a3f9ee9c43871778e6fab28744bc452cd785f8)

##### Avoids crash in ticket PDF for very long summary items

`Bugfix` | [OGC-3566](https://linear.app/onegovcloud/issue/OGC-3566) | [bb626b6514](https://github.com/onegov/onegov-cloud/commit/bb626b6514a8adc33e3b07b458d3fa519762a1de)

### Ris

##### Changes address and activates links.

`Feature` | [OGC-3499](https://linear.app/onegovcloud/issue/OGC-3499) | [9b610cf025](https://github.com/onegov/onegov-cloud/commit/9b610cf025b88b4cf0ebfc3d6f736037d5609a90)

##### Rename for label of members.

`Feature` | [OGC-3484](https://linear.app/onegovcloud/issue/OGC-3484) | [3e676e5bfd](https://github.com/onegov/onegov-cloud/commit/3e676e5bfd0d91956d9b0f0ff3049d18f3673902)

##### Allows to edit commission members

`Feature` | [OGC-3522](https://linear.app/onegovcloud/issue/OGC-3522) | [31b0bfebbc](https://github.com/onegov/onegov-cloud/commit/31b0bfebbc76519e0031f1c58a4e9e8ba0ac16fb)

### Winterthur

##### Avoids sefgault on 502 error from roadwork backend

`Bugfix` | [OGC-3560](https://linear.app/onegovcloud/issue/OGC-3560) | [ef2496d446](https://github.com/onegov/onegov-cloud/commit/ef2496d446a2e0cb56f17e1296e0f97560f44ce0)

## 2026.52

`2026-10-13` | [eeb6c96513...ea126c44fd](https://github.com/OneGov/onegov-cloud/compare/eeb6c96513^...ea126c44fd)

## 2026.51

`2026-10-12` | [ac20a1737f...ac20a1737f](https://github.com/OneGov/onegov-cloud/compare/ac20a1737f^...ac20a1737f)

## 2026.50

`2026-10-12` | [59be39b99d...08adf8cd27](https://github.com/OneGov/onegov-cloud/compare/59be39b99d^...08adf8cd27)

### Api

##### Add page_size for number of entries per page

`Feature` | [OGC-3474](https://linear.app/onegovcloud/issue/OGC-3474) | [fa214c17d9](https://github.com/onegov/onegov-cloud/commit/fa214c17d9a3e67ea45a8cc89e92426ba9d840b7)

##### Avoids N+1 query on events endpoint

`Performance` | [ONEGOV-CLOUD-601](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-601) | [fb6a627e26](https://github.com/onegov/onegov-cloud/commit/fb6a627e269ce209f791f6285655c9e4442c8a88)

##### Avoids frozen date types in form test

Use the current date in the relative-range test so Freezegun cannot
replace the date type while Pydantic builds the model. Use `ConfigDict`
for the generated form model to satisfy mypy.

`Other` | [3b408299e3](https://github.com/onegov/onegov-cloud/commit/3b408299e33f346a84a7a4bfc5627d23d0eab1c5)

### Core

##### Hardens widget structure injection detection against html entities

`Bugfix` | [OGC-3541](https://linear.app/onegovcloud/issue/OGC-3541) | [3ee6a3e1f6](https://github.com/onegov/onegov-cloud/commit/3ee6a3e1f60df9b4f8e2202fffc5bc50fa80d486)

##### Hardens widget structure injection detection against CDATA

`Bugfix` | [OGC-3541](https://linear.app/onegovcloud/issue/OGC-3541) | [43ed0ea5f7](https://github.com/onegov/onegov-cloud/commit/43ed0ea5f7c48f68adee961eecb5ff82dffe3018)

##### Hardens widgets against injection into TAL directives

`Bugfix` | [OGC-3541](https://linear.app/onegovcloud/issue/OGC-3541) | [11e87dbdf4](https://github.com/onegov/onegov-cloud/commit/11e87dbdf43f7aceca4c272ac40529662b83ab80)

### Org

##### Adds an image cropper to some of the image upload entry points

`Feature` | [OGC-677](https://linear.app/onegovcloud/issue/OGC-677) | [648cbb55a7](https://github.com/onegov/onegov-cloud/commit/648cbb55a774e4dfe7454b80ffc6c078e4a37788)

##### Adds a better diff view for audit trail.

`Feature` | [OGC-3481](https://linear.app/onegovcloud/issue/OGC-3481) | [d7725b8786](https://github.com/onegov/onegov-cloud/commit/d7725b878693406ef2a407e22377be2ed736c962)

##### Adds a pricing scheme for Horwerhalle

`Feature` | [OGC-3193](https://linear.app/onegovcloud/issue/OGC-3193) | [ad6e5d19cc](https://github.com/onegov/onegov-cloud/commit/ad6e5d19cc33599846cba5154aabeae695ae71a3)

##### Add data retention settings for audit trail.

`Feature` | [OGC-3452](https://linear.app/onegovcloud/issue/OGC-3452) | [a58c301423](https://github.com/onegov/onegov-cloud/commit/a58c301423e5ab3a61caa231c30c2c6105064cc4)

##### Make start for commission membership optional.

`Feature` | [OGC-3490](https://linear.app/onegovcloud/issue/OGC-3490) | [1c839c03bc](https://github.com/onegov/onegov-cloud/commit/1c839c03bcc17ee11b66bef43678451c6b11a85f)

##### Adds scheduled publication to political businesses.

`Feature` | [OGC-3488](https://linear.app/onegovcloud/issue/OGC-3488) | [9fd3a9dd53](https://github.com/onegov/onegov-cloud/commit/9fd3a9dd53636a418f18dbb6fcf5fa234fc14b58)

##### Add registration cancellation confirmation.

`Bugfix` | [OGC-3482](https://linear.app/onegovcloud/issue/OGC-3482) | [59be39b99d](https://github.com/onegov/onegov-cloud/commit/59be39b99d9c7ec5ece9bc3a474e04767680c6d4)

##### Guards against invalid data when confirming/finalizing reservations

When we detect invalid submission data, we now redirect back to the form
view, so those errors can be corrected. Generally it wasn't possible to
provoke any errors by using the application normally, but opening the
same submission in multiple browser windows/tabs or manually changing
the URL can bypass some of the validation, so it's only caught at the
very end, when we try to complete the submission.

`Bugfix` | [ONEGOV-CLOUD-5ZZ](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5ZZ) | [c012c78235](https://github.com/onegov/onegov-cloud/commit/c012c78235ba27ac01d07014895cbe150eef1607)

### Pas

##### Extends import to cover intercantonal commissions.

`Bugfix` | [OGC-3515](https://linear.app/onegovcloud/issue/OGC-3515) | [9b80d52d8b](https://github.com/onegov/onegov-cloud/commit/9b80d52d8b5b31a2a731eeb53a0fcd371c9062c1)

##### Fixes a bug with zero-duration attendance.

`Bugfix` | [OGC-3527](https://linear.app/onegovcloud/issue/OGC-3527) | [f45baae4da](https://github.com/onegov/onegov-cloud/commit/f45baae4dadc9541bcf020768c8d8e80877844a8)

##### Fix an indication error in allowances for "Kontrollliste XLSX".

`Bugfix` | [OGC-3529](https://linear.app/onegovcloud/issue/OGC-3529) | [c1356a1dba](https://github.com/onegov/onegov-cloud/commit/c1356a1dbaf55620b01d1463d5ebe1e863987a2c)

##### Fix attendance eligibility checks for the meeting date.

`Bugfix` | [OGC-3530](https://linear.app/onegovcloud/issue/OGC-3530) | [62c87e1b5d](https://github.com/onegov/onegov-cloud/commit/62c87e1b5daa085ef6e7cab31a72889a70b0edbf)

##### Deduplicate parliamentarians in bulk selection.

`Bugfix` | [178e3d5f95](https://github.com/onegov/onegov-cloud/commit/178e3d5f955704b180f309e63a71fe23558ec9b8)

##### Disallow negative numbers.

`Bugfix` | [7a94cf8b1e](https://github.com/onegov/onegov-cloud/commit/7a94cf8b1ef652c34379a2d97eba99b0a17a7f4b)

##### Disable scrolling in number field.

`Bugfix` | [OGC-3535](https://linear.app/onegovcloud/issue/OGC-3535) | [94b416cd83](https://github.com/onegov/onegov-cloud/commit/94b416cd8384dc7253e63ea982c391d1388f0cd1)

### Ris

##### Add additional enum role.

`Feature` | [OGC-3497](https://linear.app/onegovcloud/issue/OGC-3497) | [7250b8e9ed](https://github.com/onegov/onegov-cloud/commit/7250b8e9ed89d6a14eb12c54089522ed859245b6)

##### Add new political business status 'submitted'.

`Feature` | [OGC-3498](https://linear.app/onegovcloud/issue/OGC-3498) | [6deefbfefd](https://github.com/onegov/onegov-cloud/commit/6deefbfefd31ba6e0f34ad008c2b01c76d79e534)

##### Adds new text field to political businesses.

`Feature` | [OGC-3491](https://linear.app/onegovcloud/issue/OGC-3491) | [a2fd2e09c6](https://github.com/onegov/onegov-cloud/commit/a2fd2e09c6f4522dac0073bd1f441914d340293d)

##### Allows restricting access to political businesses.

`Feature` | [OGC-3487](https://linear.app/onegovcloud/issue/OGC-3487) | [d802681f73](https://github.com/onegov/onegov-cloud/commit/d802681f736deb455ef971a1daad0136c6045618)

### Search

##### Gets rid of `ThreadPoolExecutor` for full reindex

We were seeing strange issues and it doesn't look like it
actually improves performance, in some cases it even is
quite a bit slower, than doing it synchronously, probably
due to the added overhead of opening and closing new
database connections.

`Bugfix` | [OGC-3528](https://linear.app/onegovcloud/issue/OGC-3528) | [8005eb1534](https://github.com/onegov/onegov-cloud/commit/8005eb1534da4b48530e2f8ce7fb8599b2f13b92)

### User

##### Ensures `mtan-setup` can only be accessed during activation

`Bugfix` | [OGC-3540](https://linear.app/onegovcloud/issue/OGC-3540) | [7f4ee82cd0](https://github.com/onegov/onegov-cloud/commit/7f4ee82cd0da714dde502bc9c99a9a47c0db4d5a)

##### Ensures `mtan-setup` cannot be carried over from incomplete login

`Bugfix` | [95f0351058](https://github.com/onegov/onegov-cloud/commit/95f0351058f869708f79700a1d0444fe8e61e2ec)

## 2026.49

`2026-09-25` | [2de18b788e...9739489665](https://github.com/OneGov/onegov-cloud/compare/2de18b788e^...9739489665)

### Town6

##### Show new release notes

`Feature` | [OGC-643](https://linear.app/onegovcloud/issue/OGC-643) | [88a3c82d03](https://github.com/onegov/onegov-cloud/commit/88a3c82d03e5f542df035b88729dcdd1cb62a2d9)

## 2026.48

`2026-09-25` | [5efd8fe8fd...1d21cab334](https://github.com/OneGov/onegov-cloud/compare/5efd8fe8fd^...1d21cab334)

### Api

##### Extends paginated API endpoints with total item and pages counts

`Feature` | [OGC-3478](https://linear.app/onegovcloud/issue/OGC-3478) | [b56df2fb08](https://github.com/onegov/onegov-cloud/commit/b56df2fb08ff45cbb4a6d9575bfe50308fb7bb73)

##### Guards against malformed and incorrect API keys

`Bugfix` | [ONEGOV-CLOUD-5Z4](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5Z4) | [7e56d18f5a](https://github.com/onegov/onegov-cloud/commit/7e56d18f5a02bb64e61397610c5ba39260631ad1)

##### Fixes handling of file uploads through JSON API

Previously the JSON path neglected to populate `file` and `filename` on
the corresponding form field, which causes issues on any code path that
tries to access them, rather than relying on the `data` attribute alone.

`Bugfix` | [ONEGOV-CLOUD-5Z9](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5Z9) | [85c9f520ba](https://github.com/onegov/onegov-cloud/commit/85c9f520bacec5c42186e2568ee6ac6ac07780ab)

##### Prevents cache roundtrips for custom event tags, request cached now

`Performance` | [ONEGOV-CLOUD-5Z3](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5Z3) | [0e3960fc60](https://github.com/onegov/onegov-cloud/commit/0e3960fc605259479efcba11a3897157478064a4)

### Core

##### Add cache report tool for debugging

In analogy to sql_query_report

`Feature` | [NONE](#NONE) | [7d09a4ea43](https://github.com/onegov/onegov-cloud/commit/7d09a4ea43f56f309c880adcb05e537f2e6d761d)

### Directory

##### Fix flaky ordering assertion in entry collection test

`Bugfix` | [NONE](#NONE) | [621df30726](https://github.com/onegov/onegov-cloud/commit/621df30726ad6f6a9151848e5151c9c6cfe9b6de)

### Org

##### Trim display name to be more robust in matching.

`Bugfix` | [OGC-3444](https://linear.app/onegovcloud/issue/OGC-3444) | [5efd8fe8fd](https://github.com/onegov/onegov-cloud/commit/5efd8fe8fdc2cc86802cd9955b92b46a2dc4cdb1)

##### Fixes validators on fields making use of `strip_whitespace`

Previously these fields were relying solely on `InputRequired` for
validation, which only checks the raw input prior to filtering. So we
also need `DataRequired` to make sure the filtered data also is not
empty. Using only `DataRequired` isn't quite right either, since it
may accept edits where the field is missing from the formdata. The
latter is mostly harmless, since it ensures the original data is
retained, but it might still produce surprising results for end users.

`Bugfix` | [ONEGOV-CLOUD-5Z6](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5Z6) | [29a2c6548e](https://github.com/onegov/onegov-cloud/commit/29a2c6548e8299f1b986e605517c6f38d3c778ba)

### Pas

##### Restrict bulk add commission attendance view.

`Bugfix` | [NONE](#NONE) | [fc504416c0](https://github.com/onegov/onegov-cloud/commit/fc504416c08728d76cc84efaab72233552f10683)

##### Reduce amount of log calls in import.

`Bugfix` | [b26f8e4398](https://github.com/onegov/onegov-cloud/commit/b26f8e4398919ad7a2b62bbe9a7f857d40a97fee)

### People

##### Fix NoneType for sub organisations

`Bugfix` | [ONEGOV-CLOUD-5Z5](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5Z5) | [093b73d513](https://github.com/onegov/onegov-cloud/commit/093b73d51362d3268f76a7fdcfd3a35a5e7a533e)

### Reservation

##### Adds ics subscribe url to email confirmation, add limited summary view via durable magic link (no login)

This replaces the single mtan access in the confirmation email with a durable link to a limited summary view with option to (citizen) login.

`Feature` | [OGC-2313](https://linear.app/onegovcloud/issue/OGC-2313) | [98f9b88820](https://github.com/onegov/onegov-cloud/commit/98f9b888200eeb712cfb2973d16c6338ca17b960)

### Ris

##### Change labels for commission and political group members

`Feature` | [OGC-3461](https://linear.app/onegovcloud/issue/OGC-3461) | [e1e596363c](https://github.com/onegov/onegov-cloud/commit/e1e596363cd430cec4877e4289eb8d35bd8bb2b5)

##### Order members of political groups alphabetically

`Bugfix` | [OGC-3460](https://linear.app/onegovcloud/issue/OGC-3460) | [0d57fd7651](https://github.com/onegov/onegov-cloud/commit/0d57fd7651d07004c50ec913e9ed3cb08c71341b)

##### Fix sidebar label for commissions

`Bugfix` | [OGC-3462](https://linear.app/onegovcloud/issue/OGC-3462) | [fc502e1433](https://github.com/onegov/onegov-cloud/commit/fc502e14337938f0e32ae5d177932419422668ff)

### Town6

##### Show new release notes

`Feature` | [OGC-643](https://linear.app/onegovcloud/issue/OGC-643) | [79676718db](https://github.com/onegov/onegov-cloud/commit/79676718dbdac99f8287f93d50e9cb4afce89572)

## 2026.47

`2026-09-17` | [6bf623e9f7...c597ea5333](https://github.com/OneGov/onegov-cloud/compare/6bf623e9f7^...c597ea5333)

### Api

##### Extends `Collection+JSON` templates with additional metadata

This adds the extra fields `required`, `fieldset`, `depends_on` and
`value_json_schema` to template items, to give more detailed information
on what kind of JSON values these endpoints expect to receive.

`Feature` | [OGC-3410](https://linear.app/onegovcloud/issue/OGC-3410) | [5627d5289e](https://github.com/onegov/onegov-cloud/commit/5627d5289e86e82c879bade3de9d224a2c67905a)

### Core

##### Add audit trail.

`Feature` | [OGC-180](https://linear.app/onegovcloud/issue/OGC-180) | [6bf623e9f7](https://github.com/onegov/onegov-cloud/commit/6bf623e9f75542974cab59c3180c8cdbe3a29cf5)

##### Replace `bleach`, `html2text`, `urlextract` with `turbohtml`

`Performance` | [a099b6270f](https://github.com/onegov/onegov-cloud/commit/a099b6270f00e6481b6f56382423c6aef19391d4)

### Feriennet

##### Fix volunteer bug

`Bugfix` | [PRO-1600](https://linear.app/projuventute/issue/PRO-1600) | [c147bcbeb1](https://github.com/onegov/onegov-cloud/commit/c147bcbeb1dfbb52c700d8b0f9a06b8205fa44ab)

### Org

##### Fixes pasting topics into iframe topics

`Bugfix` | [ONEGOV-CLOUD-5Z0](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5Z0) | [f48abd2622](https://github.com/onegov/onegov-cloud/commit/f48abd2622e10e8d4769b470451dac34cff56370)

##### Allow wildcard CSP domains for iFrame URLs

`Bugfix` | [PRO-1583](https://linear.app/projuventute/issue/PRO-1583) | [ed1c89d156](https://github.com/onegov/onegov-cloud/commit/ed1c89d1563927614a00435f367465b9ec065692)

### Pay

##### Makes sure invoice items cannot be orphaned and deletes orphans

`Bugfix` | [ONEGOV-CLOUD-5Z1](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5Z1) | [271f4cb329](https://github.com/onegov/onegov-cloud/commit/271f4cb329e26743b67d9f8747f0d53821568675)

### User

##### Adds inline user search

`Feature` | [PRO-1472](https://linear.app/projuventute/issue/PRO-1472) | [34843bb32b](https://github.com/onegov/onegov-cloud/commit/34843bb32b97e3e6511871cedb3f2b98d7ecfbd0)

## 2026.46

`2026-09-15` | [a3d2533914...44eba53408](https://github.com/OneGov/onegov-cloud/compare/a3d2533914^...44eba53408)

### Org

##### Fix some design issues

`Bugfix` | [bce284739a](https://github.com/onegov/onegov-cloud/commit/bce284739a450838c229a47e62d60a0611b63d6c)

### Ticket

##### Fix missing icon message button

`Bugfix` | [NONE](#NONE) | [540c80e981](https://github.com/onegov/onegov-cloud/commit/540c80e981b1e01457e7f98992bdc971f0029a07)

##### Align font size of refund payment and view invoice buttons

`Bugfix` | [NONE](#NONE) | [8e55333a18](https://github.com/onegov/onegov-cloud/commit/8e55333a182c48cbfde1cb6c7bcfa74ea15575d9)

## 2026.45

`2026-09-11` | [fca8cf953e...79364de951](https://github.com/OneGov/onegov-cloud/compare/fca8cf953e^...79364de951)

### Api

##### Eager load occurrence/event data preventing N+1 queries

`Performance` | [ONEGOV-CLOUD-5YE](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5YE) | [9318f57eb5](https://github.com/onegov/onegov-cloud/commit/9318f57eb5e4dee3c9fce0266d1214ff9fc9443f)

##### Undefer/eaglerly load directory entry preventing n+1 queries

`Performance` | [ONEGOV-CLOUD-5YD](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5YD) | [0458296019](https://github.com/onegov/onegov-cloud/commit/0458296019188bd37963fb1e357c16d312aa7f33)

### Feriennet

##### Fixes deletion of users that have made payments

The deletion failed because the delete view didn't unlink invoice items
from their linked payments before trying to delete them.

`Bugfix` | [ONEGOV-CLOUD-5YK](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5YK) | [3dcccfb038](https://github.com/onegov/onegov-cloud/commit/3dcccfb03810f57415cc43efe30c7652f3665a18)

##### Alert when submitting empty volunteer cart

`Bugfix` | [ONEGOV-CLOUD-5YN](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5YN) | [2fa6716f79](https://github.com/onegov/onegov-cloud/commit/2fa6716f79e5666b6a4b9e7dc6b7e74d2d902edf)

##### Add missing volunteer state for export

`Bugfix` | [ONEGOV-CLOUD-5YR](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5YR) | [a2f687c58b](https://github.com/onegov/onegov-cloud/commit/a2f687c58b5c71c1c3d806b2178b3d4d1a7d4d78)

##### Batch load occasions for activities preventing N+1 queries

`Performance` | [ONEGOV-CLOUD-5YJ](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5YJ) | [a61a48dac7](https://github.com/onegov/onegov-cloud/commit/a61a48dac7a9f252603f8bcd5a11c7e4a79379be)

### Org

##### Switch to edit mode for resources recipients form layout

`Feature` | [NONE](#NONE) | [c505ca8125](https://github.com/onegov/onegov-cloud/commit/c505ca812598504ce940d8760e77a5d87203e156)

##### Allows form submissions to be entered via the forms API

This also solidifies the existing rudimentary support for submitting
form data as a Collection+JSON payload by converting a given form into
a pydantic model and validating the JSON payload based on that model.

`Feature` | [OGC-3410](https://linear.app/onegovcloud/issue/OGC-3410) | [6ca237f426](https://github.com/onegov/onegov-cloud/commit/6ca237f426aa7c3bd6adc470a739dc481adb5796)

##### Cli event fetch extended to support cross-namespace imports

`Feature` | [OGC-3417](https://linear.app/onegovcloud/issue/OGC-3417) | [de9ea7b0c7](https://github.com/onegov/onegov-cloud/commit/de9ea7b0c727a31fd1ed4b4eb95ada8af3889d67)

##### Adds PDF attachments to reservation acceptance messages.

`Feature` | [OGC-3371](https://linear.app/onegovcloud/issue/OGC-3371) | [a88c1bf753](https://github.com/onegov/onegov-cloud/commit/a88c1bf753ec35450199cc4779723fa9633026ff)

##### Delete past registration window with accepted submissions

`Bugfix` | [OGC-3059](https://linear.app/onegovcloud/issue/OGC-3059) | [cdee4b3c41](https://github.com/onegov/onegov-cloud/commit/cdee4b3c4185c4ba8904af393267032f062b61b0)

### Pas

##### Fixes bug with missing `commission_id` check.

`Bugfix` | [OGC-3435](https://linear.app/onegovcloud/issue/OGC-3435) | [d4f150db40](https://github.com/onegov/onegov-cloud/commit/d4f150db40b71b0974cc8d0483081f1b32c5ed75)

### User

##### Allow multiple external groups per role.

Role mappings now accept either a single external group name or a list of
group names while preserving the existing configuration syntax.

`Feature` | [OGC-3430](https://linear.app/onegovcloud/issue/OGC-3430) | [b7858c376f](https://github.com/onegov/onegov-cloud/commit/b7858c376fcd761deec90a728943924aca3f13be)

##### Sanitize stringified repr tag values and fix HH:MM delivery-times

PRO-1580 — Some user tags were stored as the Python repr of a list ("['Sport']", "[]") instead of the list contents.

OGC-3205 (follow-up) — The sanitize added above strips every non-alphanumeric server-side, and tags-input.js already stripped them client-side, so ":" was removed from HH:MM delivery times ("07:05" -> "07 05")

`Bugfix` | [OGC-3205](https://linear.app/onegovcloud/issue/OGC-3205) | [4721706456](https://github.com/onegov/onegov-cloud/commit/47217064568bf9d69fdd3703139b267d89753b3d)

### Winterthur

##### Fix design bug

`Bugfix` | [d17d6678a0](https://github.com/onegov/onegov-cloud/commit/d17d6678a0a0014b546a95129e5904f95ee3b50c)

## 2026.44

`2026-09-07` | [45425254cf...56ddb7b035](https://github.com/OneGov/onegov-cloud/compare/45425254cf^...56ddb7b035)

### Agency

##### Fixes academic name rendering.

`Bugfix` | [OGC-3416](https://linear.app/onegovcloud/issue/OGC-3416) | [b1b383d89c](https://github.com/onegov/onegov-cloud/commit/b1b383d89c18843d2b0220faaa84498b2c5218d3)

### Core

##### Fix moving pages above the first item.

Root pages start with order 0. Moving a page above the first one used
0 / 2, leaving both pages at order 0. Use `first_order - 1` instead.

`Bugfix` | [OGC-3419](https://linear.app/onegovcloud/issue/OGC-3419) | [473b6b8df7](https://github.com/onegov/onegov-cloud/commit/473b6b8df75169aa3d4492abb606153036563887)

### Feriennet

##### Add CLI for searching ferienpass instances

Lists ferienpass instances that are in the specified state

`Feature` | [2b58e238b7](https://github.com/onegov/onegov-cloud/commit/2b58e238b79f260e1fbeae3db70f71628cb741af)

##### Restore tracking blocked by CSP

- Add web.cmp.usercentrics.eu to frame-src; mirror inherited child-src frame sources so video embeds keep working
- Add 'unsafe-eval' to script-src for GTM custom JavaScript variables

`Feature` | [PRO-1570](https://linear.app/projuventute/issue/PRO-1570) | [3d287ac838](https://github.com/onegov/onegov-cloud/commit/3d287ac838afb05105f2341a1328fec741bbd895)

##### User deletion bug

User with attendees connected to invoice items couldn't be deleted.

`Bugfix` | [OGC-1594](https://linear.app/onegovcloud/issue/OGC-1594) | [c57ac32820](https://github.com/onegov/onegov-cloud/commit/c57ac3282065127e73b0154e86d9042854c09b2d)

### Ferienpass

##### Add CLI for searching ferienpass instances with specific phase

`Feature` | [51c75b8551](https://github.com/onegov/onegov-cloud/commit/51c75b8551c6705a486b13df26c08564b753f80b)

### Org

##### Add pdf attachement to customer message.

`Feature` | [OGC-3424](https://linear.app/onegovcloud/issue/OGC-3424) | [237230d57e](https://github.com/onegov/onegov-cloud/commit/237230d57e62d76418829a2271d5887d3338ef84)

### Pas

##### Don't auto-expand files dropdown; breaks Intercooler

`Bugfix` | [OGC-3429](https://linear.app/onegovcloud/issue/OGC-3429) | [207709148d](https://github.com/onegov/onegov-cloud/commit/207709148d8bdf66e075b258ab8e4d5836baf8ee)

### Reservation

##### Add row-glow for anchor links in find a spot

`Feature` | [NONE](#NONE) | [3b8a908168](https://github.com/onegov/onegov-cloud/commit/3b8a90816842ecb9db3d86319ca109acfaf49ea9)

### Reservations

##### Fix wrong time when selecting slot in second half of day

Use 24h format for slot times

`Bugfix` | [OGC-3425](https://linear.app/onegovcloud/issue/OGC-3425) | [071b230c00](https://github.com/onegov/onegov-cloud/commit/071b230c005b6cb4bcf80371d8b42906164f88fb)

### Resource

##### Calendar subscription shows access hint (same as resource)

`Feature` | [OGC-3415](https://linear.app/onegovcloud/issue/OGC-3415) | [c490bca857](https://github.com/onegov/onegov-cloud/commit/c490bca857fd8f6162ab6febc280878448a161f9)

### Winterthur

##### Design adjusments

`Feature` | [OGC-3404](https://linear.app/onegovcloud/issue/OGC-3404) | [fb8248915c](https://github.com/onegov/onegov-cloud/commit/fb8248915c01502c59a3c5799f98c2a9ca6d9729)

## 2026.43

`2026-08-30` | [ff591f5e87...771dc57c3f](https://github.com/OneGov/onegov-cloud/compare/ff591f5e87^...771dc57c3f)

### Feriennet

##### Volunteers

Volunteer submissions are now tickets

`Feature` | [1e6bb4537d](https://github.com/onegov/onegov-cloud/commit/1e6bb4537dad459d68688deb54a1db08d81d37a6)

## 2026.42

`2026-08-28` | [82c3f9e52f...2bd89f0ffc](https://github.com/OneGov/onegov-cloud/compare/82c3f9e52f^...2bd89f0ffc)

### Activity

##### Avoids missing type information in table join

`Bugfix` | [ONEGOV-CLOUD-5XY](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5XY) | [5aea017a23](https://github.com/onegov/onegov-cloud/commit/5aea017a23a6e5d3ae5ef709df5050101e6ef7ff)

### Core

##### Removes `fs`/`PyFilesystem` dependency

`fs` is no longer maintained and its spiritual successor does not have
any type hints yet. So we replaced it with a minimal implementation that
only supports OS based filesystems.

This also eventually gets rid of a dependency on `setuptools < 82`,
since this is one of the only two remaining packages that uses old-style
`pkg_resources` based namespace packages.

`Feature` | [OGC-1607](https://linear.app/onegovcloud/issue/OGC-1607) | [4d7ef8dffe](https://github.com/onegov/onegov-cloud/commit/4d7ef8dffe06cb4a4342d517012a0f71a1e8bb6a)

##### Removes remaining dependencies on `pkg_resources`

`Feature` | [OGC-3400](https://linear.app/onegovcloud/issue/OGC-3400) | [a175041156](https://github.com/onegov/onegov-cloud/commit/a1750411569088049fc723101a393e3db2d3645d)

##### Extend emoji ranges in html_to_text plaintext filter

`Feature` | [PRO-1411](https://linear.app/projuventute/issue/PRO-1411) | [5238b18c4c](https://github.com/onegov/onegov-cloud/commit/5238b18c4ca02efb17452e2c09356be58dc6af96)

### Directory

##### Resolve FIXME in handle edit directory

`Feature` | [NONE](#NONE) | [c81f8b0e83](https://github.com/onegov/onegov-cloud/commit/c81f8b0e83980a558ce1a6bf89651389fa078898)

### Event

##### Fixes "event_filter_values violates not-null constraint".

`Bugfix` | [OGC-3403](https://linear.app/onegovcloud/issue/OGC-3403) | [60ce080e28](https://github.com/onegov/onegov-cloud/commit/60ce080e284d5806f7b1223ac4fac9493b7ed45c)

### Events

##### Cli command to translate existing tags after switching to custom tags

`Feature` | [OGC-3114](https://linear.app/onegovcloud/issue/OGC-3114) | [7fa32ce779](https://github.com/onegov/onegov-cloud/commit/7fa32ce7791515ecb0920b6304e28fab2078d8e6)

### Feriennet

##### Add matching tests documenting wish-count neutrality

- wish count itself gives no advantage (equal priority = arbitrary tie-break)
- priority (starring) is the actual lever, not wish count
- a lower-priority wish can never displace a higher-priority one
- the absolute 3-star cap structurally favours low-wish children, who can star their whole wishlist while many-wish children can only cover part

the algorithm does not prefer few-wish children; the perceived effect comes from starring and the non-proportional star cap.

`Feature` | [PRO-1428](https://linear.app/projuventute/issue/PRO-1428) | [3a3b4ffe2d](https://github.com/onegov/onegov-cloud/commit/3a3b4ffe2d20e213ba7546c3b9192036c7c58fa2)

##### Adds test proofing fairness of matching algorithm

`Feature` | [PRO-1428](https://linear.app/projuventute/issue/PRO-1428) | [f702cfcd9b](https://github.com/onegov/onegov-cloud/commit/f702cfcd9be2d66b8a9319635669757dbe1d3a67)

##### Make target group a drop-down for notification templates

`Feature` | [PRO-1562](https://linear.app/projuventute/issue/PRO-1562) | [881c19bf52](https://github.com/onegov/onegov-cloud/commit/881c19bf52d74b6b054e10e4bd70de4f3c194a06)

##### Remove stale volunteer state

On the feriennet demo instance cancelled volunteer state reached the db. The commit was later reverted, data remains

`Bugfix` | [ONEGOV-CLOUD-5FX](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5FX) | [bd3716ac1e](https://github.com/onegov/onegov-cloud/commit/bd3716ac1e22076bd392eebabfabf41766de67d3)

### Org

##### Add bulk copy allocation rules.

`Feature` | [OGC-3270](https://linear.app/onegovcloud/issue/OGC-3270) | [0218d431c1](https://github.com/onegov/onegov-cloud/commit/0218d431c1dd423b3bde262b5a15d6c6efe2c3ec)

##### Show page keywords more prominentely.

`Feature` | [OGC-3362](https://linear.app/onegovcloud/issue/OGC-3362) | [461acda642](https://github.com/onegov/onegov-cloud/commit/461acda64264733f6f64f4d5c733b22129af8abb)

##### Displays holidays in find-your-spot results

`Feature` | [OGC-3384](https://linear.app/onegovcloud/issue/OGC-3384) | [0cd99c8dc4](https://github.com/onegov/onegov-cloud/commit/0cd99c8dc48cfca4f5f7053324752de4849fb530)

##### Rename to information architecture and fix view for Safari/Webkit browser

`Feature` | [OGC-3359](https://linear.app/onegovcloud/issue/OGC-3359) | [dac2e5b1b4](https://github.com/onegov/onegov-cloud/commit/dac2e5b1b44b9e28b1d53712ab5be357217462ef)

##### Allows "Kategorie" to be defined in a fieldset in pricing scheme

`Feature` | [OGC-3115](https://linear.app/onegovcloud/issue/OGC-3115) | [a198305026](https://github.com/onegov/onegov-cloud/commit/a198305026441d303082430085430461fc6fb5bc)

##### Add search to settings.

Also creates an explicit setting view registry.

`Feature` | [OGC-3385](https://linear.app/onegovcloud/issue/OGC-3385) | [eaf610e489](https://github.com/onegov/onegov-cloud/commit/eaf610e4899697be0c43e15ba9f2f50e6df6bfff)

##### Resolve template name clash for `/invoices`

Feriennet's invoices.pt isn't the same thing as org/town6's invoices.pt. Two unrelated features independently picked the same generic filename

`Bugfix` | [ONEGOV-CLOUD-5XX](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5XX) | [1220ac8a61](https://github.com/onegov/onegov-cloud/commit/1220ac8a610144770f393fe6b98faac1727e0d4e)

##### Fixes crash when editing huge availability periods

This also increases the previously imposed upper limit for availability
period size from two years to five years, since we seem to be able to
just about cope with that amount. Anything larger still seems unwise.

`Bugfix` | [OGC-3412](https://linear.app/onegovcloud/issue/OGC-3412) | [dda23e3591](https://github.com/onegov/onegov-cloud/commit/dda23e35913cc9c9a370745864e539c9e318eae3)

##### Limits availability periods to a maximum duration of two years

Previously this was unlimited and ended up with some customers creating
ranges spanning 5+ years, which made the rules virtually un-editable and
un-deletable.

The limit only applies to the initial range, auto-extending the period
still works indefinitely.

`Performance` | [OGC-3114](https://linear.app/onegovcloud/issue/OGC-3114) | [c4e9bd4d42](https://github.com/onegov/onegov-cloud/commit/c4e9bd4d42c8943aae4b265e7b7f85cfc2198ebf)

### Pas

##### Fixes `changes.pt` appearance.

`Bugfix` | [OGC-3397](https://linear.app/onegovcloud/issue/OGC-3397) | [b42d010378](https://github.com/onegov/onegov-cloud/commit/b42d010378589fedc32cc84356997ac58e45a51c)

### Reservation

##### Allows more than one parent resource per resource

`Feature` | [OGC-3402](https://linear.app/onegovcloud/issue/OGC-3402) | [04cc199a6b](https://github.com/onegov/onegov-cloud/commit/04cc199a6be37fcc1cad6cf9dafdf00d31ea2c36)

##### Fix pricing snapshot migration that zeroed invoices

The Store pricing settings on reservations migration zeroed the stored price of many reservations, which made refresh_invoice_items (triggered e.g. by adding a surcharge/discount) wipe the invoice line and drop the payment (OGC-3406).

Re-run the corrected migration under a new name so it executes again on already-upgraded databases, fixing three bugs that caused the zeroing:

    the allocation lookup matched the wrong pricing_method constants (price_per_item/price_per_hour instead of per_item/per_hour),
    the resource = mirror_of guard was mis-parenthesised (AND bound tighter than the following ORs), and
    the resource-content fallback read content->'price_per_item', but the resource stores that value under price_per_reservation.

Add an org upgrade task to recompute invoice lines and payments that a post-rollout refresh had already zeroed. Scoped to reservation invoices modified on or after the backfill rollout (2026-08-18) that are tied to a paying reservation — a per_item/per_hour allocation, or a per_item resource and refreshed only when safe (manual, still-open payment).

`Bugfix` | [OGC-3406](https://linear.app/onegovcloud/issue/OGC-3406) | [6408ca8401](https://github.com/onegov/onegov-cloud/commit/6408ca8401f7a645645b9ab4f7c4d26022f25ec0)

##### Ensures `orm_cached` blocking resources get flushed

This also fixes a regression in `_blocking_resource_id_mapping`

`Bugfix` | [69c9b3d26e](https://github.com/onegov/onegov-cloud/commit/69c9b3d26e4fa6f84060c7d1b30b85f55ec8c280)

### Search

##### Lower ranking of RIS meeting/meeting item/political business documents in search results

Lowering of parties and politicians is not needed

`Feature` | [OGC-3387](https://linear.app/onegovcloud/issue/OGC-3387) | [a4dc8b832b](https://github.com/onegov/onegov-cloud/commit/a4dc8b832bb7e99a610971b654a2fb0bf58acdaa)

##### Add rank modifier to search index

`Feature` | [NONE](#NONE) | [fc20f30b42](https://github.com/onegov/onegov-cloud/commit/fc20f30b42bb6d76bfafb090d4548e9d1abdfdfd)

### Town6

##### Add/fix missing breadcrumbs

`Feature` | [NONE](#NONE) | [2a68c9b247](https://github.com/onegov/onegov-cloud/commit/2a68c9b24747c5369cde2fccd7a1dfc7eaa90a06)

## 2026.41

`2026-08-14` | [9d645df6d9...78e2baf9d4](https://github.com/OneGov/onegov-cloud/compare/9d645df6d9^...78e2baf9d4)

### Core

##### Add retry for `cached plan must not change result type`.

`Bugfix` | [OGC-3383](https://linear.app/onegovcloud/issue/OGC-3383) | [0cadc0cc30](https://github.com/onegov/onegov-cloud/commit/0cadc0cc30c68aedc48a8ca11f5a23ec39bb6eb2)

### Directory

##### Permit email notifications with signed PDF attached

`Feature` | [OGC-3098](https://linear.app/onegovcloud/issue/OGC-3098) | [16c35e942d](https://github.com/onegov/onegov-cloud/commit/16c35e942dea1d4549876020afdb127fa26c8317)

##### Gracefully handle invalid export format

`Bugfix` | [ONEGOV-CLOUD-5XS](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5XS) | [50eede211e](https://github.com/onegov/onegov-cloud/commit/50eede211e1e2e4e7913a0cb85376eb4a19dd177)

### Feriennet

##### Improve number formatting

Separates groups of thousands 1´000 (locale specific separator)

`Feature` | [NONE](#NONE) | [b8ab6518d1](https://github.com/onegov/onegov-cloud/commit/b8ab6518d10014d3360b83c77d52bdef8b6d9b87)

##### Fix billings shows manual positions from other periods

`Bugfix` | [OGC-1565](https://linear.app/onegovcloud/issue/OGC-1565) | [426942cc1d](https://github.com/onegov/onegov-cloud/commit/426942cc1d10c9006f1fafd208aeed58b21c1ca3)

### Form

##### Adds support for fieldsets in nested formcode fields

This also makes sure that fieldsets that only contain hidden fields
will get hidden themselves, until at least one of the fields is visible.

`Feature` | [OGC-3367](https://linear.app/onegovcloud/issue/OGC-3367) | [24779c2ae5](https://github.com/onegov/onegov-cloud/commit/24779c2ae5c250095edcbd1888df750cb817fdee)

##### Fix translation extraction for validation messages

`Bugfix` | [NONE](#NONE) | [c678995028](https://github.com/onegov/onegov-cloud/commit/c678995028d6233320beed0a52845987c99497a5)

### Formcode

##### Fix invalid comment indent for options

`Bugfix` | [ONEGOV-CLOUD-5XR](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5XR) | [8964088f07](https://github.com/onegov/onegov-cloud/commit/8964088f07e2a2506ab2d1483c4a048b27d80aa3)

### Org

##### Adds a second iCal url, which includes blocking resources

By default we only include reservations on the specific resource the
iCal subscription is made for, in order to avoid duplicate events when
subscribing to more than one related resource. But sometimes it is more
desirable to include the reservations on blocking resources, so we now
provide that option via a second url.

`Feature` | [OGC-3378](https://linear.app/onegovcloud/issue/OGC-3378) | [00c09808f7](https://github.com/onegov/onegov-cloud/commit/00c09808f78547dfb1e1cdda0476c3b8aeb52272)

##### Adds cost object/invoicing party settings to forms/directories

`Feature` | [OGC-3333](https://linear.app/onegovcloud/issue/OGC-3333) | [e4f28ee5d7](https://github.com/onegov/onegov-cloud/commit/e4f28ee5d7ff5c96ff6f4898a9221c1d3c8a7576)

##### Adds proper cancel links to editor views

`Bugfix` | [OGC-3361](https://linear.app/onegovcloud/issue/OGC-3361) | [9d645df6d9](https://github.com/onegov/onegov-cloud/commit/9d645df6d942b81eaf5f4f43e74acb8da1947cc5)

##### Optimize ticket assignment user queries.

`Bugfix` | [OGC-3381](https://linear.app/onegovcloud/issue/OGC-3381) | [ddf18693a8](https://github.com/onegov/onegov-cloud/commit/ddf18693a83000bbc3c63bb47e37f95df14cceb3)

##### Stores pricing settings on reservations, so they remain stable

Previously price calculations always referenced the current state of the
pricing settings on the targeted resource/allocation, which could lead
to issues in the transition period, when those settings change, since
old reservations should still calculate their prices according to the
rules when they were first made.

We now store the settings on each reservation, similar to how we store
custom form definitions along with each form submission, so old
submissions always remain valid.

`Bugfix` | [OGC-3382](https://linear.app/onegovcloud/issue/OGC-3382) | [3d96bde972](https://github.com/onegov/onegov-cloud/commit/3d96bde972e142aa095bcd78815f65ce5464bbfd)

### Reservation

##### Send reservation reminder email 10 days in advance

`Feature` | [OGC-3224](https://linear.app/onegovcloud/issue/OGC-3224) | [ba80f96163](https://github.com/onegov/onegov-cloud/commit/ba80f96163fb4f0bb9e6816255919e36541dca03)

##### Ensure ticket deletion does not leave slots behind, cleanup orphaned ReservedSlots

`Bugfix` | [OGC-3388](https://linear.app/onegovcloud/issue/OGC-3388) | [4dcfc9389f](https://github.com/onegov/onegov-cloud/commit/4dcfc9389f5ddb0e352e41831100fa34ecdaa7f9)

##### Adds missing test file [skip-ci]

`Bugfix` | [OGC-3388](https://linear.app/onegovcloud/issue/OGC-3388) | [a0de20d114](https://github.com/onegov/onegov-cloud/commit/a0de20d114b1c08b24d07496a710de098645490c)

### Tests

##### Waits for async formcode renders in browser tests [skip-ci]

Since the Playwright port, find_by_css(...) does no retries (compared to splinter), we wrap only the reads that depend on the async response in wait_for(...), so they poll until the render settles

`Bugfix` | [NONE](#NONE) | [ca0619789a](https://github.com/onegov/onegov-cloud/commit/ca0619789a98634cdc7ba6e92cae406f5ed2f307)

## 2026.40

`2026-08-10` | [9659e4e9ca...0d74f9c3d6](https://github.com/OneGov/onegov-cloud/compare/9659e4e9ca^...0d74f9c3d6)

### Feriennet

##### Occasion clone points to the current or upcoming period if any

`Feature` | [OGC-1524](https://linear.app/onegovcloud/issue/OGC-1524) | [9d470c2cd0](https://github.com/onegov/onegov-cloud/commit/9d470c2cd008523df5b24323a94af405f8e9c29e)

### Org

##### Adds custom reservation pricing scheme for Stadtschulen Zug

`Feature` | [OGC-3115](https://linear.app/onegovcloud/issue/OGC-3115) | [ca7bd12260](https://github.com/onegov/onegov-cloud/commit/ca7bd12260d734e9dc394bdc91c16a8a8e8fc874)

##### Restore Redactor selection in Safari

`Bugfix` | [OGC-3363](https://linear.app/onegovcloud/issue/OGC-3363) | [1f32ce7cea](https://github.com/onegov/onegov-cloud/commit/1f32ce7cea00dde516bbd3855334bbe9fc76e5cc)

### Pdf

##### Guard against emtpy html after cleaning in `mini_html`

`Bugfix` | [OGC-3373](https://linear.app/onegovcloud/issue/OGC-3373) | [e894609850](https://github.com/onegov/onegov-cloud/commit/e8946098506578c739a88c7d01d8e83b16e245cd)

### Ticket

##### Delete referenced invoice items prior deleting the ticket

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7644103474/](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7644103474/) | [1240a31b9a](https://github.com/onegov/onegov-cloud/commit/1240a31b9aea33230f0c55734284014b49b95e26)

### User

##### Fixes type conversion error in raw SQL query

`Bugfix` | [ONEGOV-CLOUD-5XM](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5XM) | [745dcee104](https://github.com/onegov/onegov-cloud/commit/745dcee104de214fb819b9e3c4be163cee91777c)

### Winterthur

##### Winterthur UI

New UI Elements for winterthur

`Feature` | [OGC-3358](https://linear.app/onegovcloud/issue/OGC-3358) | [9659e4e9ca](https://github.com/onegov/onegov-cloud/commit/9659e4e9caf3640cdb7385103f5a56c0acba79d8)

## 2026.39

`2026-07-31` | [6fb336f4d2...7347b5857e](https://github.com/OneGov/onegov-cloud/compare/6fb336f4d2^...7347b5857e)

### Core

##### Pin `cssselect` < 1.5.0 to fix `pyquery` compatibility issue [skip-ci]

`cssselect` 1.5.0 changed the signature of `XPathExpr.join`, removing parameters 
(`closing_combiner`, `has_inner_condition`) that `pyquery`'s `cssselectpatch.py` 
still expects.

`Bugfix` | [NONE](#NONE) | [60ef8e0eb9](https://github.com/onegov/onegov-cloud/commit/60ef8e0eb9b4134ac45eb42bfb4d83f2707a03c3)

### Form

##### Adds an internal storage format for formcode

Previously we stored formcode as text and had to be able to parse old
formcode ad infinitum, which creates a lot of issues, since we cannot
easily fix issues in our parser, or make syntax improvements.

With an internal storage format we can change the parser more liberally
since we should always be able to generate valid formcode, that obeys
the new rules, from the internally stored format.

Additionally this allows us to generate a JSON schema for our internal
representation, which should make it easier to generate forms using an
LLM, since they now can be restricted to valid output using the schema.

`Feature` | [OGC-3329](https://linear.app/onegovcloud/issue/OGC-3329) | [179669acf7](https://github.com/onegov/onegov-cloud/commit/179669acf7856e6b8077b6cb7b7c7d79015c4224)

### Org

##### Improve edit bar for several views

`Feature` | [NONE](#NONE) | [6fb336f4d2](https://github.com/onegov/onegov-cloud/commit/6fb336f4d234dbf5e5b2014b55f2baa0a8c76d0c)

##### Extend phone number validator

`Feature` | [OGC-236](https://linear.app/onegovcloud/issue/OGC-236) | [70940edefa](https://github.com/onegov/onegov-cloud/commit/70940edefa36a744a78ba69becf2db007b552062)

##### Add possibility of adding year in holidays.

`Feature` | [OGC-2385](https://linear.app/onegovcloud/issue/OGC-2385) | [50686ab325](https://github.com/onegov/onegov-cloud/commit/50686ab32599f7a12b46e0333850e258ca3d3456)

##### Replace history back with return-to for several views

`Feature` | [NONE](#NONE) | [54bc35d77c](https://github.com/onegov/onegov-cloud/commit/54bc35d77ccf1f2366e021e13bdb6e21b2a34dc0)

##### Warn if overlaps occur in availability periods in add / edit.

`Feature` | [OGC-2602](https://linear.app/onegovcloud/issue/OGC-2602) | [88d62a22b7](https://github.com/onegov/onegov-cloud/commit/88d62a22b746cf35e9208a27ec032b440a89d364)

##### Fixes regression in counting affected allocations.

`Feature` | [OGC-2602](https://linear.app/onegovcloud/issue/OGC-2602) | [76aa575f4d](https://github.com/onegov/onegov-cloud/commit/76aa575f4d1ee4d6c526341e71ae3ca5cdf7e51e)

##### Adds view for topic hierarchy (information architecture)

`Feature` | [OGC-3359](https://linear.app/onegovcloud/issue/OGC-3359) | [0a89c4aa9e](https://github.com/onegov/onegov-cloud/commit/0a89c4aa9e0ec34a533846122a0c7f39223c29bc)

##### Topic chart now exports the full chart for svg as for png

`Feature` | [OGC-3359](https://linear.app/onegovcloud/issue/OGC-3359) | [d31acdb58f](https://github.com/onegov/onegov-cloud/commit/d31acdb58f5e4f0df4a488687fa7b0435153355b)

##### Show any available provider more prominently for login.

`Bugfix` | [OGC-2490](https://linear.app/onegovcloud/issue/OGC-2490) | [0195ed6bef](https://github.com/onegov/onegov-cloud/commit/0195ed6befb01f026f5bc8412083455105859d13)

##### Counts matching allocations in SQL.

`Bugfix` | [OGC-2602](https://linear.app/onegovcloud/issue/OGC-2602) | [942df2b523](https://github.com/onegov/onegov-cloud/commit/942df2b52369e2e499fb74ed04f7499d29926fef)

### Search

##### Adds re-try mechanism while re-indexing

A failed re-indexing will surface as an error now

`Feature` | [PRO-1568](https://linear.app/projuventute/issue/PRO-1568) | [442bbbeeed](https://github.com/onegov/onegov-cloud/commit/442bbbeeede7b328c5f8ed2fa89d26fb008038dd)

### Ticket

##### Auto-accept for form submissions or reservations should report the auto-accept user in the activity messages

`Bugfix` | [OGC-3256](https://linear.app/onegovcloud/issue/OGC-3256) | [e17bad6af1](https://github.com/onegov/onegov-cloud/commit/e17bad6af1562c465737167f5dcfc836a4013e41)

## 2026.38

`2026-07-23` | [f8f1cd2ec2...3773241d93](https://github.com/OneGov/onegov-cloud/compare/f8f1cd2ec2^...3773241d93)

### Agency

##### Adds converter for query parameter browse

The converter became necessary after upgrading to psycopg 3 with stricter typing

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7624203551](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7624203551) | [d1c82ce96e](https://github.com/onegov/onegov-cloud/commit/d1c82ce96ec0f3885995ae599ed954894f633bab)

### Event

##### Fixes the N+1 query by dropping eagerly loading on the unused relationships in the iCal export

`Performance` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7605741267](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7605741267) | [4678f5e291](https://github.com/onegov/onegov-cloud/commit/4678f5e29169e2781ce05b50adaa695767cf0561)

### Org

##### Adds CLI command to migrate existing event tags to new custom tags

`Feature` | [OGC-3332](https://linear.app/onegovcloud/issue/OGC-3332) | [d3683beafd](https://github.com/onegov/onegov-cloud/commit/d3683beafd9b4e8b6844d27ad98600bf1d97797e)

### Pas

##### Fix presidency rate for role transitions and refactor.

`Feature` | [OGC-3325](https://linear.app/onegovcloud/issue/OGC-3325) | [44df0a85ad](https://github.com/onegov/onegov-cloud/commit/44df0a85adcbae4a7c634c8cc0900c71d7bd0464)

## 2026.37

`2026-07-17` | [4190ad6573...47118622bd](https://github.com/OneGov/onegov-cloud/compare/4190ad6573^...47118622bd)

### Electionday

##### Adds support for eCH-0252 V2 and views for municipality results

`Feature` | [OGC-3103](https://linear.app/onegovcloud/issue/OGC-3103) | [4190ad6573](https://github.com/onegov/onegov-cloud/commit/4190ad6573083cc37ae8e01f85c94dc081140323)

##### Fix GROUP BY error in municipality archive query

`Bugfix` | [OGC-3103](https://linear.app/onegovcloud/issue/OGC-3103) | [75a79952b4](https://github.com/onegov/onegov-cloud/commit/75a79952b40271b6076dd1d2a98a15dd64e270c7)

### Org

##### Adds a preview field for short links

`Feature` | [OGC-3259](https://linear.app/onegovcloud/issue/OGC-3259) | [ffb0067dc6](https://github.com/onegov/onegov-cloud/commit/ffb0067dc6b31a8627e7420c2810d951c4f4837a)

##### Hide local login with JS.

Previous commit of OGC-3264 missed this JS change.

`Feature` | [OGC-3264](https://linear.app/onegovcloud/issue/OGC-3264) | [bc58f9e6c9](https://github.com/onegov/onegov-cloud/commit/bc58f9e6c971099234aa841f5ae425adb1e7ad1e)

##### Round invoice to 0.05 before grand total.

`Feature` | [OGC-2957](https://linear.app/onegovcloud/issue/OGC-2957) | [c2244f1296](https://github.com/onegov/onegov-cloud/commit/c2244f1296efd61fb4d98ad6cf7d0eadb986dfa6)

### Wab

##### Small improvements for municipality views (#2588)

`Feature` | [OGC-3103](https://linear.app/onegovcloud/issue/OGC-3103) | [27942811ee](https://github.com/onegov/onegov-cloud/commit/27942811ee98b7dd98ac1c90ffec1c58f14ae643)

## 2026.36

`2026-07-14` | [6ed7ab5b4f...70aaa8d6a7](https://github.com/OneGov/onegov-cloud/compare/6ed7ab5b4f^...70aaa8d6a7)

### Org

##### Add requested editor options

Added several new options in editor:
- subscipt
- alphanumeric lists
-  blockquote

`Feature` | [7b3dff2fbe](https://github.com/onegov/onegov-cloud/commit/7b3dff2fbee3f09b799886d707fdd314c96ac5e1)

##### Hide local login behind toggle if external providers exist.

`Feature` | [OGC-3264](https://linear.app/onegovcloud/issue/OGC-3264) | [de2f2a2ab7](https://github.com/onegov/onegov-cloud/commit/de2f2a2ab7cd78ea0306859d20fb923ac276666b)

##### Fixes layout in user management.

`Bugfix` | [OGC-3252](https://linear.app/onegovcloud/issue/OGC-3252) | [6ed7ab5b4f](https://github.com/onegov/onegov-cloud/commit/6ed7ab5b4f3bf00b2f31f810b3bc681788294836)

### Pas

##### Sync KUB roles and commission memberships by external ID.

Add `external_kub_id` to parliamentarian roles and commission
memberships and use it as the stable identity during KUB imports.

The previous importer identified memberships using a tuple of person,
organisation, role and additional information. Separate membership
periods with the same values therefore collided, causing closed periods
to overwrite active ones.

This specifically affected parliamentarians who temporarily left the
Kantonsrat and later rejoined with the same party, role and additional
information.

`Bugfix` | [OGC-3263](https://linear.app/onegovcloud/issue/OGC-3263) | [2501f61500](https://github.com/onegov/onegov-cloud/commit/2501f615002e9764d3650039d93a3971fce50aa5)

### Reservation

##### Adds reservation cancellation path to resources

`Feature` | [OGC-3064](https://linear.app/onegovcloud/issue/OGC-3064) | [edd404aa11](https://github.com/onegov/onegov-cloud/commit/edd404aa117ffa3e9e705134f823a0075a753844)

### Town6

##### Newsletter Text

Rename send button text to avoid confusion

`Bugfix` | [OGC-2967](https://linear.app/onegovcloud/issue/OGC-2967) | [45195751d8](https://github.com/onegov/onegov-cloud/commit/45195751d80232580f6158b33af0cd7c445357e6)

## 2026.35

`2026-07-14` | [3ff298f50b...96fd1197e1](https://github.com/OneGov/onegov-cloud/compare/3ff298f50b^...96fd1197e1)

### Core

##### Switches database driver from psycopg2 to psycopg

`Feature` | [OGC-3039](https://linear.app/onegovcloud/issue/OGC-3039) | [ce334dafba](https://github.com/onegov/onegov-cloud/commit/ce334dafba0209adeaebd0225262350268dc8489)

##### Removes pglast pin [skip-ci]

`Feature` | [OGC-3257](https://linear.app/onegovcloud/issue/OGC-3257) | [e0d0828a40](https://github.com/onegov/onegov-cloud/commit/e0d0828a402804f6ed3ad0e3470ccce451392237)

##### Fix linter after removing pglast pin [skip-ci]

`Feature` | [NONE](#NONE) | [04fe0d184b](https://github.com/onegov/onegov-cloud/commit/04fe0d184bbd04452b85bf7845b2182283a31626)

### Directory

##### Admin notification emails for building permit workflow

Admins can get notified when publication starts and ends with all the details and hash to prove publication.

`Feature` | [OGC-3097](https://linear.app/onegovcloud/issue/OGC-3097) | [6c9360ae3a](https://github.com/onegov/onegov-cloud/commit/6c9360ae3afc6d7da91f0fbf2c1aaefaee319bf9)

##### Fix migration for a renamed and changed field

`Bugfix` | [OGC-3241](https://linear.app/onegovcloud/issue/OGC-3241) | [df86ca3a04](https://github.com/onegov/onegov-cloud/commit/df86ca3a04491500b553c051602daad20f157681)

### Event

##### Supports mapping a Guidle tag to multiple tags

The import tagmap now reads repeated source rows as multiple target tags, so a single Guidle/JSON tag can expand into several onegov tags. Example: 'Brauchtum / Fest': ['Brauchtum', 'Fest']. A single tag in Guidle maps to multiple tags in onegov-cloud

`Feature` | [OGC-3208](https://linear.app/onegovcloud/issue/OGC-3208) | [c4d89df409](https://github.com/onegov/onegov-cloud/commit/c4d89df409272bd7285ed436265e03328b631168)

##### Now exports fields `highlight` and `syndicate`

Event exports (excel, csv, json, xml) now contain the fields `highlight` and `syndicate`

`Feature` | [OGC-3238](https://linear.app/onegovcloud/issue/OGC-3238) | [b84abca079](https://github.com/onegov/onegov-cloud/commit/b84abca07925d3e895aa5995576e68c2ce437a3c)

### Fsi

##### Don't autmatically send mails when changing course status

`Feature` | [OGC-3230](https://linear.app/onegovcloud/issue/OGC-3230) | [f5725871d4](https://github.com/onegov/onegov-cloud/commit/f5725871d4aef145125c8322505102e78d19202d)

### Org

##### Allows resource URLs to be changed, like forms and pages

`Feature` | [OGC-3200](https://linear.app/onegovcloud/issue/OGC-3200) | [a7dd17f616](https://github.com/onegov/onegov-cloud/commit/a7dd17f616a17371bee9e3f83930b1dcf3e05756)

##### Displays holidays in occupancy view

`Feature` | [OGC-3255](https://linear.app/onegovcloud/issue/OGC-3255) | [bf4978d647](https://github.com/onegov/onegov-cloud/commit/bf4978d64734be6cdbdd8b03be47654ca3b0b46c)

##### Command line import for Horw

`Feature` | [OGC-3228](https://linear.app/onegovcloud/issue/OGC-3228) | [e94d5f19c3](https://github.com/onegov/onegov-cloud/commit/e94d5f19c3d1547453f9b9d68d41798068556e83)

##### Make title for event list text customizable

`Feature` | [OGC-3034](https://linear.app/onegovcloud/issue/OGC-3034) | [0959dfa101](https://github.com/onegov/onegov-cloud/commit/0959dfa1019e48a534e578390156f0784e89e0fb)

##### Adds ability to add generic link to daily newsletter.

`Feature` | [OGC-3239](https://linear.app/onegovcloud/issue/OGC-3239) | [17be8700ba](https://github.com/onegov/onegov-cloud/commit/17be8700ba2679eb4cfb1f89ae79edec63410222)

##### Select all, deselect all are spread over the full width

`Bugfix` | [OGC-3253](https://linear.app/onegovcloud/issue/OGC-3253) | [32d2acbdd5](https://github.com/onegov/onegov-cloud/commit/32d2acbdd50491576237274c2d39930bfc424f8a)

### Pas

##### Allow decimal places in rate sets.

`Bugfix` | [OGC-3242](https://linear.app/onegovcloud/issue/OGC-3242) | [4cc06c17e4](https://github.com/onegov/onegov-cloud/commit/4cc06c17e460f22bff32b60e1f3b8fa73cefad11)

##### Moves almost all rate set fields to Decimal.

`Bugfix` | [OGC-3242](https://linear.app/onegovcloud/issue/OGC-3242) | [e0bb4b3a7c](https://github.com/onegov/onegov-cloud/commit/e0bb4b3a7c3825869d30373b703f14e3b580521d)

### Town6

##### Make text options dropdown scrollable

`Feature` | [OGC-2953](https://linear.app/onegovcloud/issue/OGC-2953) | [e75ddd6d48](https://github.com/onegov/onegov-cloud/commit/e75ddd6d48c69150ab20d48df6963d15faf32bdb)

## 2026.34

`2026-07-02` | [168ae64ff2...8a49c335f8](https://github.com/OneGov/onegov-cloud/compare/168ae64ff2^...8a49c335f8)

### Agency

##### Card width

`Bugfix` | [OGC-3222](https://linear.app/onegovcloud/issue/OGC-3222) | [c0f8075076](https://github.com/onegov/onegov-cloud/commit/c0f8075076ee42812ee84fe905d64d4df65fea09)

### Core

##### Fix changelog generator by preventing sub-release tags to match. Increase to 100 releases listed in CHANGES.md [skip-ci]

`Feature` | [NONE](#NONE) | [256a4228a0](https://github.com/onegov/onegov-cloud/commit/256a4228a04486947d2572728c5d6bb0432658e7)

##### Fix before_cursor_execute handlers blocking ROLLBACK TO SAVEPOINT on INERROR connections

Both activate_schema and limit_session_lifetime fire on every cursor execution, including the internal ROLLBACK TO SAVEPOINT issued by SQLAlchemy's begin_nested() recovery. On a connection already in INERROR state their inner cursor.execute() calls raise InFailedSqlTransaction before the ROLLBACK statement ever reaches PostgreSQL, leaving the connection permanently stuck in INERROR.

Fix: check whether the statement parameter starts with ROLLBACK TO SAVEPOINT at the top of both handlers and return early.

`Bugfix` | [OGC-3223](https://linear.app/onegovcloud/issue/OGC-3223) | [f7200ab100](https://github.com/onegov/onegov-cloud/commit/f7200ab100a1c889bfb5856d298d9f8e31837bcb)

##### Fixes regression in metadata creation for enums

`Bugfix` | [34eda1cc02](https://github.com/onegov/onegov-cloud/commit/34eda1cc027e7f72b3758990b9e4575f83ea6e44)

### Directory

##### Adds has per directory entry

Each directory entry holds a SHA1 hash of all field values and associated file checksums. The hash is recalculated on every change/update. Also the hash is visible on the api.

`Feature` | [OGC-3096](https://linear.app/onegovcloud/issue/OGC-3096) | [de8bb04d2b](https://github.com/onegov/onegov-cloud/commit/de8bb04d2b69a49f7afd2e83df0358dfc2b2196a)

##### Adds hash per directory entry

Each directory entry holds a SHA-1 hash of all field values and associated file checksums. The hash will be updated on any change to either content or files implemented through an observer.
The hash is visible for managers and mTAN authenticated users. Also the hash is exposed on the API.

`Feature` | [OGC-3096](https://linear.app/onegovcloud/issue/OGC-3096) | [1cbafc7da4](https://github.com/onegov/onegov-cloud/commit/1cbafc7da4d7a49ba6ba1a7eb4549ef35f5bfb11)

### Election Day

##### Ignore invalid domain values in archive search filter

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7579899470](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7579899470) | [1aea5c311d](https://github.com/onegov/onegov-cloud/commit/1aea5c311d857fc55d029d06b12189779d05312c)

### Feriennet

##### Replace banners

`Feature` | [PRO-1574](https://linear.app/projuventute/issue/PRO-1574) | [22faac2878](https://github.com/onegov/onegov-cloud/commit/22faac28785b230bbdc4c0a54947fe669e14d483)

##### Fixes biling import icon not being rendered.

`Bugfix` | [OGC-1563](https://linear.app/onegovcloud/issue/OGC-1563) | [4654d393f1](https://github.com/onegov/onegov-cloud/commit/4654d393f19c2311b9c6cb9c48f88fe88a9293ed)

### File

##### Stores signing requests, so we can accurately bill customers

This also sends monthly signing statistics and adds a CLI command to
generate old statistics as far as a year back, once this change has
been running for at least a year.

`Feature` | [OGC-3099](https://linear.app/onegovcloud/issue/OGC-3099) | [ee94405afa](https://github.com/onegov/onegov-cloud/commit/ee94405afa6ae0726a49bc799daf82dfbd366792)

### Org

##### Fix number matching to support prefixed identifiers.

Previously, '1234-5678' would not match 'AKK-1234-5678'.

`Feature` | [OGC-3145](https://linear.app/onegovcloud/issue/OGC-3145) | [344d057f1d](https://github.com/onegov/onegov-cloud/commit/344d057f1dddd03ee89aacc4da35f0ec588adba2)

##### Adds user-configurable short links that redirect to a given path

These short links take the form of `https://govikon.ch/@shortlink`

`Feature` | [OGC-3158](https://linear.app/onegovcloud/issue/OGC-3158) | [4a51b3a038](https://github.com/onegov/onegov-cloud/commit/4a51b3a038c8bb67e252efc1a7da92e2c6156351)

##### Displays configured holidays in resource allocation calendars

`Feature` | [OGC-2968](https://linear.app/onegovcloud/issue/OGC-2968) | [d52fcbb9d8](https://github.com/onegov/onegov-cloud/commit/d52fcbb9d85336a7e6b956f2221d36b5d9ed92b9)

##### Fixes default language for RSS feed

If by any reason the organizations locales is not set, the RSS feed failed as no default language was assigned

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/4098479098](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/4098479098) | [9745b56b4d](https://github.com/onegov/onegov-cloud/commit/9745b56b4d6de197ab9824753795344cb9b94ede)

##### Handle missing file field in upload view

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/4098479098/EVENTS/7A45F0A784BE47518E26AC6366F2458E](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/4098479098/EVENTS/7A45F0A784BE47518E26AC6366F2458E) | [f5f888e27f](https://github.com/onegov/onegov-cloud/commit/f5f888e27f2e8d965cca6946f4e6b3d16ce581df)

##### Fixes regression in allocation rule deletion with zero candidates

`Bugfix` | [OGC-3236](https://linear.app/onegovcloud/issue/OGC-3236) | [831cf4ca66](https://github.com/onegov/onegov-cloud/commit/831cf4ca666ec93b90630a7d7e1437767d274f6c)

##### Fixes unstable sort order of whitelisted iFrame domains

`Bugfix` | [OGC-3196](https://linear.app/onegovcloud/issue/OGC-3196) | [45528466f9](https://github.com/onegov/onegov-cloud/commit/45528466f9979c59a9295ba5772e42668ec70e7c)

##### Prevent removing event filters that are still applied on events

`Bugfix` | [OGC-3237](https://linear.app/onegovcloud/issue/OGC-3237) | [57df5a7568](https://github.com/onegov/onegov-cloud/commit/57df5a75689c8e7bf051fe61375d7f677016457c)

##### Fix sortable

`Bugfix` | [OGC-3111](https://linear.app/onegovcloud/issue/OGC-3111) | [3b360d6bc2](https://github.com/onegov/onegov-cloud/commit/3b360d6bc2f0a6505f9cdd197abfeeb84214f7f2)

### Pas

##### Adjust booking message text.

`Bugfix` | [512682bfcf](https://github.com/onegov/onegov-cloud/commit/512682bfcf54b7703713adb62eb916d22ee34f3b)

### People

##### Adds capabilities to search for people

`Feature` | [OGC-3228](https://linear.app/onegovcloud/issue/OGC-3228) | [76c67c1f20](https://github.com/onegov/onegov-cloud/commit/76c67c1f202d7c2c2f86de511491cfe29d06b9e0)

### Town6

##### Ensure no edit mode links for sort view

This also aligns agency to town6 in regards to sort views

`Feature` | [OGC-3190](https://linear.app/onegovcloud/issue/OGC-3190) | [a9ee2ea3d5](https://github.com/onegov/onegov-cloud/commit/a9ee2ea3d58d580f9971379ff5e8b1ccc7146f5c)

##### Out-of-range year and invalid status/type params for political business view must not error and must not filter out valid results

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7576204851](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7576204851) | [a068aea847](https://github.com/onegov/onegov-cloud/commit/a068aea847fd2941d98771a17977b17d1caccd30)

## 2026.33

`2026-06-19` | [720d0843df...fd7cc2e82a](https://github.com/OneGov/onegov-cloud/compare/720d0843df^...fd7cc2e82a)

**Upgrade hints**
- `onegov-org --select /onegov_town6/* fix-submission-file-sizes`
### Core

##### Replaces `editdistance` with `rapidfuzz`

`editdistance` is no longer maintained and has some known bugs that
never got fixed.

`Bugfix` | [40cf4a56c6](https://github.com/onegov/onegov-cloud/commit/40cf4a56c6a749a5cf085cf70bc3aac45a738179)

##### Cleans up stale dependencies

`Bugfix` | [e740698bef](https://github.com/onegov/onegov-cloud/commit/e740698bef01c11a9ff5b74a8e4956345ae60686)

##### Avoids unnecessary copy when converting XLS(X) files to CSV

`Performance` | [ccbb81079b](https://github.com/onegov/onegov-cloud/commit/ccbb81079b3eb3311abcccd57ccc602ad83772cd)

### Form

##### Update image size information in submission after potential resizing

`Feature` | [OGC-3199](https://linear.app/onegovcloud/issue/OGC-3199) | [61752c305e](https://github.com/onegov/onegov-cloud/commit/61752c305e79c6aefb0a24bb46ac294ec94c0fbe)

### Foundation

##### Replaces `libsass` with dart sass binary.

`Feature` | [OGC-3071](https://linear.app/onegovcloud/issue/OGC-3071) | [d125e1c894](https://github.com/onegov/onegov-cloud/commit/d125e1c89482bb9ef61f91fc7a2959ee41429dd4)

### Org

##### Use display name for Ticket handler codes.

`Feature` | [OGC-3216](https://linear.app/onegovcloud/issue/OGC-3216) | [720d0843df](https://github.com/onegov/onegov-cloud/commit/720d0843df3211cbe5494c72f3207acad2fbcadc)

##### Replace assert current_user is not None with a Sentry warning and HTTPForbidden

Adds OrgRequest.get_current_user() which captures a Sentry warning and raises HTTPForbidden when current_user is None despite a valid session. Replaces all bare asserts across feriennet, org, town6 and translator_directory.

`Feature` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7467148569/](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7467148569/) | [a893216970](https://github.com/onegov/onegov-cloud/commit/a893216970b2006c218299cd68d7a774fee64d3e)

##### Descriptive subjects with resource, date and activity.

Subjects now show resource name, reservation date(s), and activity type
(e.g. "Turnhalle - 15.06.2026 - Anfrage") instead of generic text.
Threading via Message-ID/In-Reply-To/References already groups emails
in mail clients.

`Feature` | [OGC-2158](https://linear.app/onegovcloud/issue/OGC-2158) | [ed0d8a4526](https://github.com/onegov/onegov-cloud/commit/ed0d8a452669b679db0e6b0d18f6ed550498be22)

##### Makes resource notification delivery time configurable

`Feature` | [OGC-3205](https://linear.app/onegovcloud/issue/OGC-3205) | [e3076b731f](https://github.com/onegov/onegov-cloud/commit/e3076b731ffec8c1414fa7165a09b10421c8c27a)

### People

##### Fix potential crash in `PersonCollection.people_by_organization`

`Bugfix` | [ONEGOV-CLOUD-5FT](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5FT) | [5e1c1dfd83](https://github.com/onegov/onegov-cloud/commit/5e1c1dfd832e74e5e030a25ffced803cd1d7243b)

### Reservation

##### Fixes raises 500 when sibling slot was deleted

Catch InvalidReservationToken and InvalidReservationError from libres in the adjust_reservation view and show a user-visible error instead of an unhandled 500.

Triggered by a bug in libres where rejecting one reservation on a partly_available allocation deleted the sibling reservation's slot. The view-level catch acts as a fallback for any pre-existing inconsistent data.

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7543641349](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7543641349) | [65f4149f21](https://github.com/onegov/onegov-cloud/commit/65f4149f21c12be52a93d73b1233ddf28741fa96)

## 2026.32

`2026-06-15` | [8f95a83b07...c3dae2d191](https://github.com/OneGov/onegov-cloud/compare/8f95a83b07^...c3dae2d191)

**Upgrade hints**
- onegov-translator --select /translator_directory/* strip-whitespace-from-names
### Agency

##### Skip agencies with no portrait during link check

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7541280427](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7541280427) | [f3347bed56](https://github.com/onegov/onegov-cloud/commit/f3347bed565df36101b8fe75a941690bfacf88d3)

### Directory

##### Replaces DuplicateEntry error with an automated increased suffix as name

`Feature` | [OGC-3178](https://linear.app/onegovcloud/issue/OGC-3178) | [3fc05807de](https://github.com/onegov/onegov-cloud/commit/3fc05807de2fc993020b611921e773ac44e50d7b)

##### Derive populate_obj exclude set from directory structure fields

Previously the exclude fields were derived by field type and some needed to be added explicitly

`Bugfix` | [OGC-3195](https://linear.app/onegovcloud/issue/OGC-3195) | [8f95a83b07](https://github.com/onegov/onegov-cloud/commit/8f95a83b07d146481293cc8ce736f374ea3f64e4)

### Election Day

##### SEO and Open Graph for WAB applications

`Feature` | [OGC-3169](https://linear.app/onegovcloud/issue/OGC-3169) | [250e96c455](https://github.com/onegov/onegov-cloud/commit/250e96c455ff61b4d2f9ac0b25569659142f93ba)

### Form

##### Emits error for field with no type definition in formcode

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7538527054](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7538527054) | [d88a4f1bd4](https://github.com/onegov/onegov-cloud/commit/d88a4f1bd4b242b297e6300fb26213d1412dbb5c)

### Landsgemeinde

##### Add title to vota

Add title before vota list

`Feature` | [OGC-3137](https://linear.app/onegovcloud/issue/OGC-3137) | [bea7352b0c](https://github.com/onegov/onegov-cloud/commit/bea7352b0c010c1232ffd184bf675d2fe18fd91b)

##### Hide vota in draft state

`Bugfix` | [OGC-3130](https://linear.app/onegovcloud/issue/OGC-3130) | [4135f35751](https://github.com/onegov/onegov-cloud/commit/4135f35751d99623119651f252c1881b87f65619)

### Org

##### Add internal comments feature.

`Feature` | [OGC-3154](https://linear.app/onegovcloud/issue/OGC-3154) | [9349222ce3](https://github.com/onegov/onegov-cloud/commit/9349222ce34bdcb65f0f3fc0d31914e7d1fc4c3f)

##### Strip leading/trailing whitespace from person name fields

Adds StripWhitespaceMixin to Person, Translator, Volunteer, and CourseAttendee so whitespaces get stripped on assignment.

`Feature` | [OGC-3142](https://linear.app/onegovcloud/issue/OGC-3142) | [9136d3b1e7](https://github.com/onegov/onegov-cloud/commit/9136d3b1e7900605dbf87e51eba8f86d4a3bb33f)

##### Fix reservation form crashing on expired session

Move remove_expired_reservation_sessions to run before bound_reservations so an expired session yields a clean 403 instead of potentially crashing when the template accesses attributes of a detached SQLAlchemy object.

`Bugfix` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7432727459/ACTIVITY/](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7432727459/ACTIVITY/) | [1a9116d28c](https://github.com/onegov/onegov-cloud/commit/1a9116d28c791dc28556ff49d21d55984597ebb1)

##### Improvements to visual appearance internal comments.

`Bugfix` | [OGC-3164](https://linear.app/onegovcloud/issue/OGC-3164) | [235f291e87](https://github.com/onegov/onegov-cloud/commit/235f291e8749830cca6f8e8b2b13053eab17c7d8)

### Pdf

##### Fix mypy errors for pdfrw PdfReader import.

pdfrw now has type stubs, so import-untyped is no longer the correct
ignore code; use attr-defined since PdfReader is not exposed at the
package's top level in those stubs.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>

`Other` | [1298f2e72c](https://github.com/onegov/onegov-cloud/commit/1298f2e72c4e896ce2fee7bf08ca6e1ea42a16c8)

### Town6

##### Fix scrollable when scrolling up

`Bugfix` | [OGC-3111](https://linear.app/onegovcloud/issue/OGC-3111) | [72a31fe12d](https://github.com/onegov/onegov-cloud/commit/72a31fe12d6b9ff495639914260be3e285448086)

## 2026.31

`2026-06-05` | [cdf0b667e6...8da184cd73](https://github.com/OneGov/onegov-cloud/compare/cdf0b667e6^...8da184cd73)

### Core

##### Fix ruff F811 errors [skip-ci]

`Bugfix` | [NONE](#NONE) | [3225e9fca1](https://github.com/onegov/onegov-cloud/commit/3225e9fca18ff43858a886e20e1b5a5cc7accdcf)

##### Avoids `BrowserSession.pop` causing changes for non-existent keys

This also cleans up some old sharp corners in the API

`Bugfix` | [5d1ad99e55](https://github.com/onegov/onegov-cloud/commit/5d1ad99e5583327b556f595e426a59800e9c98a4)

##### Replace N+1 has_table queries with single get_table_names on schema init

The fix fetches all existing table names in the schema with a single Inspector.get_table_names() call, then passes only the missing tables to create_all(..., checkfirst=False), reducing from O(n) to O(1)

`Performance` | [HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7357002739/](#HTTPS://SEANTIS-GMBH.SENTRY.IO/ISSUES/7357002739/) | [8b4fe610f6](https://github.com/onegov/onegov-cloud/commit/8b4fe610f6721407587f9b0c50fb71977071152e)

### Directory

##### Exclude all property names from the wtforms setattr loop

`Bugfix` | [OGC-3195](https://linear.app/onegovcloud/issue/OGC-3195) | [f23b9262a2](https://github.com/onegov/onegov-cloud/commit/f23b9262a2b1aee24d6685a72d268a3ce848759b)

##### Explicitly include coordinates property in wtforms setattr loop

`Bugfix` | [OGC-3195](https://linear.app/onegovcloud/issue/OGC-3195) | [a99ca6283e](https://github.com/onegov/onegov-cloud/commit/a99ca6283e74801b8196b258d709ede17df19d11)

### Onboarding

##### Fixes town assistant.

`Bugfix` | [OGC-2727](https://linear.app/onegovcloud/issue/OGC-2727) | [ec6fb0591b](https://github.com/onegov/onegov-cloud/commit/ec6fb0591bac676680a2c186076ee3aa565c22da)

### Org

##### Remove obsolete description from page form

`Feature` | [NONE](#NONE) | [a7186f9813](https://github.com/onegov/onegov-cloud/commit/a7186f981363c8fad3e25c9d7c47c460f7f52f3a)

##### Adds keywords (e.g. synonyms) to topics/pages. Keywords are also in the search index.

`Feature` | [OGC-3155](https://linear.app/onegovcloud/issue/OGC-3155) | [b718f04d1d](https://github.com/onegov/onegov-cloud/commit/b718f04d1d6239ae287030f68c3948190602335a)

##### Fixes event search index corrupted after fetch.

The fetch CLI switches schemas multiple times in a loop (remote → local
per source key), violating the session_manager's own design contract:
"we only set the schema once per request". Any ORM flush during the
schema-switch window would send indexing signals tagged with the wrong
schema.

Wrap `from_import()` and the submit/publish/ticket block in
`disable_change_signals()`, then explicitly index each added/updated
published event after signals are restored.

`Bugfix` | [OGC-3101](https://linear.app/onegovcloud/issue/OGC-3101) | [7c3b4503f1](https://github.com/onegov/onegov-cloud/commit/7c3b4503f12a51255088e6728fb547a03f71d647)

### Pas

##### Don't show parliamentarian name in email.

`Bugfix` | [OGC-3202](https://linear.app/onegovcloud/issue/OGC-3202) | [eb9d4c8af7](https://github.com/onegov/onegov-cloud/commit/eb9d4c8af7b9211abf4f082dc10a60235e67b43f)

### Town

##### Sortable fix

The view now scrolls when dragging an item to the list edge.

`Feature` | [OGC-3111](https://linear.app/onegovcloud/issue/OGC-3111) | [cdf0b667e6](https://github.com/onegov/onegov-cloud/commit/cdf0b667e63a2288077901fe8ec818b56b569e08)

### Town6

##### Change label for all posts on homepage

This changes All articles to All posts

`Feature` | [OGC-3181](https://linear.app/onegovcloud/issue/OGC-3181) | [51023e9c40](https://github.com/onegov/onegov-cloud/commit/51023e9c40fec0ca65534a0052f414aea97a7060)

### Winterthur

##### Add iframe back button to directory entries and update it for events

`Feature` | [OGC-3176](https://linear.app/onegovcloud/issue/OGC-3176) | [23ce66cdfd](https://github.com/onegov/onegov-cloud/commit/23ce66cdfdd83533da9c893527abb0f5f8b4a151)

## 2026.30

`2026-05-28` | [11fc058f63...11fc058f63](https://github.com/OneGov/onegov-cloud/compare/11fc058f63^...11fc058f63)

## 2026.29

`2026-05-28` | [d73849d377...7e3e5ef99d](https://github.com/OneGov/onegov-cloud/compare/d73849d377^...7e3e5ef99d)

### Core

##### Turns the browser session into a `transaction` data manager

This avoids aborted/retried transactions from emitting changes to the
browser session, which could result in success messages being displayed
after a failed transaction or similar weird edge-cases.

`Bugfix` | [OGC-3182](https://linear.app/onegovcloud/issue/OGC-3182) | [45e660da37](https://github.com/onegov/onegov-cloud/commit/45e660da3796474ae990d672b0404b006c9e3377)

##### Switch from requests to niquests

`Performance` | [OGC-3166](https://linear.app/onegovcloud/issue/OGC-3166) | [51245bbbae](https://github.com/onegov/onegov-cloud/commit/51245bbbaec2637d3adc647bfc5e645b122bb570)

### Feriennet

##### Add CLI to delete activities

`Feature` | [PRO-1489](https://linear.app/projuventute/issue/PRO-1489) | [48829840f9](https://github.com/onegov/onegov-cloud/commit/48829840f982e66c12475b4c176e0543b426cd2a)

### Pas

##### Show allowances in overview.

`Feature` | [OGC-3191](https://linear.app/onegovcloud/issue/OGC-3191) | [4bad880286](https://github.com/onegov/onegov-cloud/commit/4bad88028668f1e6544b3211812555a77bfc6433)

##### Restore abschluss guard for attendance creation.

Commit da2a45a99 accidentally removed the check that prevents adding
attendances after abschluss was set for a settlement run.

`Bugfix` | [OGC-3188](https://linear.app/onegovcloud/issue/OGC-3188) | [f3859c0706](https://github.com/onegov/onegov-cloud/commit/f3859c0706b6921d7afee31fdba693c4cc65225b)

##### Change email message content slightly as per feedback.

`Bugfix` | [OGC-3186](https://linear.app/onegovcloud/issue/OGC-3186) | [5dadd6d491](https://github.com/onegov/onegov-cloud/commit/5dadd6d491b41b123c911dac9d274ab650764b41)

##### Use `created` date in email.

`Bugfix` | [e5295183b6](https://github.com/onegov/onegov-cloud/commit/e5295183b6daab04e868e86c5659a08e08bf8dee)

### Reservation

##### Adds additional DB indexes to speed up some queries

This should help with cleanups on resources with a lot of allocations
on a very long time frame.

`Performance` | [OGC-3183](https://linear.app/onegovcloud/issue/OGC-3183) | [62a08f26a5](https://github.com/onegov/onegov-cloud/commit/62a08f26a5a2553da7bdefd9718629bce98c2d07)

### Search

##### Propagate errors while updating or deleting search index

Under high load (e.g. Feriennet opening days) concurrent bookings can trigger PostgreSQL serialization failures inside the search indexer's savepoint. Previously these were silently swallowed, leaving the outer transaction dead (booking lost) while the confirmation email was still dispatched.

`Bugfix` | [PRO-1545](https://linear.app/projuventute/issue/PRO-1545) | [edf9a3830f](https://github.com/onegov/onegov-cloud/commit/edf9a3830f31b46e2b1ab4370622458ad4d717d7)

### Swissvotes

##### New Design

New design for the page.

`Feature` | [SWI-62](https://linear.app/swissvotes/issue/SWI-62) | [f5646554d5](https://github.com/onegov/onegov-cloud/commit/f5646554d57f14cd02a760504c0b7a7195c508a3)

## 2026.28

`2026-05-22` | [597bf98ef3...3de3c91a7d](https://github.com/OneGov/onegov-cloud/compare/597bf98ef3^...3de3c91a7d)

### Core

##### Allows tenant-specific email senders to be configured

`Feature` | [OGC-3078](https://linear.app/onegovcloud/issue/OGC-3078) | [1376192f24](https://github.com/onegov/onegov-cloud/commit/1376192f2494cbe775440f13d6d12efcfe0dcba7)

##### Moves `sentry_tween_factory` over `transaction_tween_factory`

This way retries on retryable transaction errors properly show up as
one transaction, instead of separate transactions for each try.

`Bugfix` | [ONEGOV-CLOUD-5FN](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5FN) | [fff59eb635](https://github.com/onegov/onegov-cloud/commit/fff59eb6354514784f67ab51d7c79bd1b8530582)

### Landsgemeinde

##### Adds tests to cover all state changes

`Feature` | [OGC-3129](https://linear.app/onegovcloud/issue/OGC-3129) | [ade1a797f8](https://github.com/onegov/onegov-cloud/commit/ade1a797f850811f568cde4901f91e4c3b18e305)

### Org

##### Uses plain search when searching terms returned by suggestions

`Bugfix` | [OGC-3029](https://linear.app/onegovcloud/issue/OGC-3029) | [b9d7678891](https://github.com/onegov/onegov-cloud/commit/b9d76788919406c69fcb7d71672f0521165d74bf)

##### Tag name

Fix view of tag names

`Bugfix` | [OGC-3083](https://linear.app/onegovcloud/issue/OGC-3083) | [18c0a5a741](https://github.com/onegov/onegov-cloud/commit/18c0a5a7418b2fbf9773fc78d8a1d30a8ea4d208)

##### Fix migrate links tool

Use re.subn to count URL occurrences per field (not just whether a field changed), and wrap the
substituted value in Markup when the original was Markup to prevent double-escaping HTML
entities.

`Bugfix` | [OGC-3003](https://linear.app/onegovcloud/issue/OGC-3003) | [c9f046568a](https://github.com/onegov/onegov-cloud/commit/c9f046568adb2d791f8dd3b38a821792a9478989)

### Pas

##### Restrict attendance forms to active members.

Bulk-add and edit forms previously showed all active parliamentarians
regardless of Kantonsrat membership. Now filters using org_type metadata
set by the KUB importer, ensuring inactive members do not appear.

`Bugfix` | [OGC-2949](https://linear.app/onegovcloud/issue/OGC-2949) | [38c4e9b04c](https://github.com/onegov/onegov-cloud/commit/38c4e9b04ce29d804a7923694c2f5c74aee919c2)

### Pay

##### Sorts invoice items by their creation date for a more stable order

`Feature` | [OGC-3127](https://linear.app/onegovcloud/issue/OGC-3127) | [e10f0f83a2](https://github.com/onegov/onegov-cloud/commit/e10f0f83a289cebb74d3f148a383ba485d0bf174)

### Swi

##### Ignore empty policy area

`Bugfix` | [SWI-63](https://linear.app/swissvotes/issue/SWI-63) | [bd370d252e](https://github.com/onegov/onegov-cloud/commit/bd370d252ef6e1ad240ad4f6152206c1b777b19e)

## 2026.27

`2026-05-15` | [51a224b031...307026ef4b](https://github.com/OneGov/onegov-cloud/compare/51a224b031^...307026ef4b)

### Activity

##### Adds additional indexes to speed up activity filters

`Performance` | [b2163c497a](https://github.com/onegov/onegov-cloud/commit/b2163c497a4bd0c8443475e6705fcc184d787595)

### Event

##### Adds additional indexes to speed up some occurrence filters

`Performance` | [4997ade328](https://github.com/onegov/onegov-cloud/commit/4997ade328542c9c84b5e97408e9f589b7e228d9)

### Feriennet

##### Volunteer Ticket

Volunteer registrations now create a ticket. The states can be changed in the ticket and mails are sent for registration and finalization.

`Feature` | [PRO-1418](https://linear.app/projuventute/issue/PRO-1418) | [5f247e5a49](https://github.com/onegov/onegov-cloud/commit/5f247e5a491640f7a936682f74a43d5852c5012d)

### Landsgemeinde

##### Sort vota within agenda item after vota.number

`Bugfix` | [OGC-3132](https://linear.app/onegovcloud/issue/OGC-3132) | [8c22b49459](https://github.com/onegov/onegov-cloud/commit/8c22b49459ac731b7c986f7b1f066aa30ccd92f7)

### Newsletter

##### Default daily newsletter checkbox is now set by default

`Feature` | [OGC-3027](https://linear.app/onegovcloud/issue/OGC-3027) | [920594cc77](https://github.com/onegov/onegov-cloud/commit/920594cc77b3074b503a97a46f5474bdae56936c)

### Org

##### Adds API endpoints for forms, resources, people and RIS

Co-authored-by: Christof Weickhardt <christof.weickhardt@seantis.ch>

`Feature` | [OGC-2905](https://linear.app/onegovcloud/issue/OGC-2905) | [f604f0c12c](https://github.com/onegov/onegov-cloud/commit/f604f0c12c4ed137e209810ed153536af7267c96)

##### Fix typos in user texts

`Bugfix` | [NONE](#NONE) | [51a224b031](https://github.com/onegov/onegov-cloud/commit/51a224b0316409ba7245def0612ab79726ec04e1)

##### Adds fallback mimetype for audio files

`Bugfix` | [OGC-3061](https://linear.app/onegovcloud/issue/OGC-3061) | [818ecf1443](https://github.com/onegov/onegov-cloud/commit/818ecf1443d9c8a80076e882cc8a5011f14b7369)

### Pas

##### Emit warning message if no user -> parliamentarian account.

`Feature` | [3a42f23e20](https://github.com/onegov/onegov-cloud/commit/3a42f23e20f122a7fedb8e7b7389ff8df0a765e1)

##### Parliamentarians see subset of commissions they are part of.

`Feature` | [03a3b42189](https://github.com/onegov/onegov-cloud/commit/03a3b421890e3840cccec78457ca41aecca61f8b)

##### Add bulk ZIP download for all parliamentarian PDFs

Adds a "All Parliamentarians (ZIP)" link to the settlement run
export page, allowing all individual parliamentarian settlement
PDFs to be downloaded in a single ZIP file.

`Feature` | [ed1682cd1c](https://github.com/onegov/onegov-cloud/commit/ed1682cd1c71cbf6beedb92e5cee17334ccd4eb9)

##### Use commission name in Abschluss email subject

When closing a commission, the notification email subject showed
the parliamentarian's name instead of the commission name.

`Bugfix` | [492c4a2657](https://github.com/onegov/onegov-cloud/commit/492c4a2657e309833eae2b2d36cde78cc53d10eb)

##### Fix date position in letter.

`Bugfix` | [67ff5b4ecc](https://github.com/onegov/onegov-cloud/commit/67ff5b4eccfca475d9d34fc21fad45b47a206bbe)

### Pay

##### Adds additional indexes to payments and invoices for faster queries

`Performance` | [8080142231](https://github.com/onegov/onegov-cloud/commit/80801422314e627e85f74b475595a9747a0dff2d)

### Search

##### Adds `--skip-ok` flag to `onegov-search index-status`

This allows for a more compact view of problematic schemas/tables

`Feature` | [b907b27dcc](https://github.com/onegov/onegov-cloud/commit/b907b27dccc558a2cb2d245380159e2f40d95e76)

## 2026.26

`2026-05-08` | [d4313d1a42...df0fd2840e](https://github.com/OneGov/onegov-cloud/compare/d4313d1a42^...df0fd2840e)

### Fsi

##### Auto send email if state changed.

`Feature` | [OGC-3136](https://linear.app/onegovcloud/issue/OGC-3136) | [23674f9cf3](https://github.com/onegov/onegov-cloud/commit/23674f9cf32aca2413ceb68abb26a01290cf56a0)

### Landsgemeinde

##### Moves vota above text in agenda item view.

`Feature` | [OGC-3133](https://linear.app/onegovcloud/issue/OGC-3133) | [42efb8e4e2](https://github.com/onegov/onegov-cloud/commit/42efb8e4e23b1b9ef2c5e678d8e558f832b12ffd)

##### Propagate draft state only downwards.

`Bugfix` | [OGC-3129](https://linear.app/onegovcloud/issue/OGC-3129) | [9a6fbc3e23](https://github.com/onegov/onegov-cloud/commit/9a6fbc3e234e6bbf60d8e7089a173c31bc3b3cd1)

### Org

##### Allow links creation directly on root level (as for pages)

The workaround was to create it on any level and move it to the root level.

`Feature` | [OGC-3118](https://linear.app/onegovcloud/issue/OGC-3118) | [33bba4d45a](https://github.com/onegov/onegov-cloud/commit/33bba4d45a2b5e8e239ff66b1e38408faac8e904)

##### Fetch command option to include imported events

`Feature` | [OGC-3140](https://linear.app/onegovcloud/issue/OGC-3140) | [1e92524250](https://github.com/onegov/onegov-cloud/commit/1e92524250e7f60cc9bea3c260541ae385411006)

##### Fixes crash in reservation acceptance PDF when submission has no renderable fields

`Bugfix` | [OGC-3138](https://linear.app/onegovcloud/issue/OGC-3138) | [5086ef771a](https://github.com/onegov/onegov-cloud/commit/5086ef771a36f6ed77117db431d8b0f5f85a50a1)

### Pas

##### Adds sync user account cli.

`Feature` | [d4313d1a42](https://github.com/onegov/onegov-cloud/commit/d4313d1a428f812749d5d4fbef8e8d260273e62f)

##### Removed add/edit/delete views.

No reason to allow manual editing, as it introduces
unnecessary risk and potential abuse.

`Feature` | [OGC-3149](https://linear.app/onegovcloud/issue/OGC-3149) | [4d3325255f](https://github.com/onegov/onegov-cloud/commit/4d3325255ff7b0604dfd7d8d11c6a45445723935)

##### Persist org_type on ParliamentarianRole via meta column.

The KUB importer knows whether a role belongs to Kantonsrat,
(via organizationTypeTitle), but this information was
discarded after import. Detecting Kantonsrat membership required a
fragile heuristic checking three columns for NULL.
Kantonsrat membership meaning being active in parliament itself, so 
it's a special kind of `ParliamentarianRole`.

`Bugfix` | [OGC-3143](https://linear.app/onegovcloud/issue/OGC-3143) | [d34177d12c](https://github.com/onegov/onegov-cloud/commit/d34177d12cd18079b9558a911f212a6d90a22e62)

##### Fix commission membership import losing role transitions.

The import key (parliamentarian_id, commission_id) allowed only one
membership per person per commission. When a person transitioned roles
(e.g. Mitglied → Präsident), the second entry overwrote the first.

`Bugfix` | [OGC-3156](https://linear.app/onegovcloud/issue/OGC-3156) | [c98acf65d8](https://github.com/onegov/onegov-cloud/commit/c98acf65d8a59ce3763e194e765d40f4a217e37b)

##### Add back the commission president view that was removed.

`Bugfix` | [f19ecab47b](https://github.com/onegov/onegov-cloud/commit/f19ecab47b0dc9360501b10470eb122f69ebc018)

### Town6

##### Fixes time display in occurrences.

`Feature` | [OGC-3144](https://linear.app/onegovcloud/issue/OGC-3144) | [ad7ce9f65e](https://github.com/onegov/onegov-cloud/commit/ad7ce9f65e5a72296913e44752d3c37dbf639bf3)

## 2026.25

`2026-04-29` | [9e5c99c325...047fbbe0d7](https://github.com/OneGov/onegov-cloud/compare/9e5c99c325^...047fbbe0d7)

### Agency

##### Fix display bug of people cards in safari

`Bugfix` | [OGC-3109](https://linear.app/onegovcloud/issue/OGC-3109) | [107321312a](https://github.com/onegov/onegov-cloud/commit/107321312afed644358a181721ddb2dc7b80a941)

### Event

##### Makes an upgrade task more robust.

In certain edge cases `values` can be None.

`Bugfix` | [1c20dcece2](https://github.com/onegov/onegov-cloud/commit/1c20dcece2d1622f03df20a03b8efa1a851df0a0)

### Org

##### Fixes AI formcoder bug (incorrect POST url).

JS sent to `/resources/new-room/formcoder`, but the view is
registered on `FormCollection`. The endpoint is always at
`/forms/formcoder`.

`Bugfix` | [OGC-3081](https://linear.app/onegovcloud/issue/OGC-3081) | [9e5c99c325](https://github.com/onegov/onegov-cloud/commit/9e5c99c3251fcb9c060a033a23de55db85639309)

##### Add missing translation for "Edit Event Filter Configuration".

`Bugfix` | [OGC-3052](https://linear.app/onegovcloud/issue/OGC-3052) | [f18cd03430](https://github.com/onegov/onegov-cloud/commit/f18cd0343055a2f932ed0c31df6675632229258a)

### Pas

##### Adds filter for import logs by user.

`Feature` | [2b3a6dfabc](https://github.com/onegov/onegov-cloud/commit/2b3a6dfabc0c45935267e9fde7d5b3700d59f4f0)

##### Map with zg_username.

`Feature` | [OGC-3112](https://linear.app/onegovcloud/issue/OGC-3112) | [43c7d2eff9](https://github.com/onegov/onegov-cloud/commit/43c7d2eff9d65a9b70b47927d6c4c0927336d2db)

##### Fixes Vice president not being detected.

`Bugfix` | [OGC-3116](https://linear.app/onegovcloud/issue/OGC-3116) | [be2e918e51](https://github.com/onegov/onegov-cloud/commit/be2e918e518512942b358e676409d76788ecbaa4)

##### Corrects wrong LiteralType

`Bugfix` | [6321d54a86](https://github.com/onegov/onegov-cloud/commit/6321d54a862170bf35ab17b6de8cabf79506b5e3)

### Winterthur

##### Fixes inline search.

Hotfix for:
sqlalchemy.exc.ProgrammingError:
(psycopg2.ProgrammingError) can't adapt type 'property'

`Bugfix` | [OGC-3119](https://linear.app/onegovcloud/issue/OGC-3119) | [8be97af686](https://github.com/onegov/onegov-cloud/commit/8be97af68678d38d84b588ecdde62f756f842517)

## 2026.24

`2026-04-24` | [5482237bcd...63ac7fac26](https://github.com/OneGov/onegov-cloud/compare/5482237bcd^...63ac7fac26)

### Api

##### New filters.

Includes also OGC-3085 which is similar.

`Feature` | [OGC-3086](https://linear.app/onegovcloud/issue/OGC-3086) | [7be5be95d6](https://github.com/onegov/onegov-cloud/commit/7be5be95d66ad56cc667e8bbbc9811a7c95fabf6)

### Feriennet

##### Fix bug where hidden needs are displayed

`Bugfix` | [PRO-1530](https://linear.app/projuventute/issue/PRO-1530) | [5482237bcd](https://github.com/onegov/onegov-cloud/commit/5482237bcd942170bd6a495e4b24b6e93346d8b0)

##### Add translations for group code

`Bugfix` | [PRO-931](https://linear.app/projuventute/issue/PRO-931) | [eeee14f0ef](https://github.com/onegov/onegov-cloud/commit/eeee14f0efe716b8089d84677ad8fc1b120fd1d8)

### Pas

##### Add missing filter for plenary session.

`Bugfix` | [70af86f00d](https://github.com/onegov/onegov-cloud/commit/70af86f00dc43aacb3db061892be2ca156fae95b)

##### Show `zg_username` on parliamentarian.

`Bugfix` | [b32b7fd8c6](https://github.com/onegov/onegov-cloud/commit/b32b7fd8c6e806c7f6b4f8355068c8a87b292d51)

## 2026.23

`2026-04-23` | [36245aaa29...ef4ba26201](https://github.com/OneGov/onegov-cloud/compare/36245aaa29^...ef4ba26201)

### Api

##### Adds a full-text search filter to each Api endpoint in Org

`Feature` | [OGC-3088](https://linear.app/onegovcloud/issue/OGC-3088) | [89afa6e0ab](https://github.com/onegov/onegov-cloud/commit/89afa6e0ab26a21b610a993cf194dcf6821e455a)

### Feriennet

##### Add content disposition attribute

Add content disposition attribute so json can be an attachment instead of being shown directly in the browser.

`Bugfix` | [PRO-1525](https://linear.app/projuventute/issue/PRO-1525) | [383ec48e61](https://github.com/onegov/onegov-cloud/commit/383ec48e61bacdb85ee5ac10bfa541cb8f62ae4f)

### Form

##### Fixes some bugs in the formcode indentation checker logic

`Bugfix` | [OGC-3110](https://linear.app/onegovcloud/issue/OGC-3110) | [5e96c08c79](https://github.com/onegov/onegov-cloud/commit/5e96c08c7996525f7e14580abdf655a5b26052f9)

### Org

##### Rearrange settings and management bar

- Added a link for User manual
- Added a new category "modules" to the global tools
- Rearranged the global tools and settings
- Added categories to settings

`Feature` | [a245aa0a42](https://github.com/onegov/onegov-cloud/commit/a245aa0a42cbe9a16ff7482bc2d425c0aa8e0f3d)

##### Enables the OneGov Api in Org apps as well, not just Town6 apps

`Feature` | [OGC-3091](https://linear.app/onegovcloud/issue/OGC-3091) | [86c800c6d5](https://github.com/onegov/onegov-cloud/commit/86c800c6d5386c536e44a12b1b7c3a2a62dbcae2)

##### Includes additional ticket information in reservations summary PDF

This additional information is only included when the context is a
single ticket, rather than a time-bounded stream of reservations.

`Feature` | [OGC-3095](https://linear.app/onegovcloud/issue/OGC-3095) | [415f877415](https://github.com/onegov/onegov-cloud/commit/415f877415bdebdf8ac06ea01eca97c27714c317)

##### Allow handlers to control ticket reopen decisions.

`Bugfix` | [254c81f313](https://github.com/onegov/onegov-cloud/commit/254c81f31316afc34c959567e4ada7cd8310c57e)

##### Fix problem with selecting additional dates

`Bugfix` | [OGC-3070](https://linear.app/onegovcloud/issue/OGC-3070) | [41759f21bb](https://github.com/onegov/onegov-cloud/commit/41759f21bb212ea9b57257f370144705861ed469)

##### Fixes a logic bug in holidays.

Erroneous superset operator was never true for all practical purposes. The
condition `self._cantons > {'TI', 'VS'}` checked whether the configured cantons
formed a strict superset of the exclusion set, meaning it only evaluated to
True when both TI and VS plus at least one additional canton were present.
Since most instances are configured with a single canton, Good Friday and
Easter Monday were silently skipped for virtually all users.

`Bugfix` | [OGC-3106](https://linear.app/onegovcloud/issue/OGC-3106) | [1bf879d3f4](https://github.com/onegov/onegov-cloud/commit/1bf879d3f47333ecfe33764663979bd3c8d29d06)

##### Add translations for "Appendix"

`Bugfix` | [OGC-3092](https://linear.app/onegovcloud/issue/OGC-3092) | [90c3880a09](https://github.com/onegov/onegov-cloud/commit/90c3880a0944b398554c635e611f479ead04b8dd)

##### Improves performance of keyword filter counts in events/directories

`Performance` | [OGC-1823](https://linear.app/onegovcloud/issue/OGC-1823) | [4383caffa3](https://github.com/onegov/onegov-cloud/commit/4383caffa3cdbc1cb4bc67e2ff4c0f97e5437f75)

### Pas

##### Bulk operations should only be edited as such.

- Enforce bulk/single edit separation
- Fix PDF spacing in address

`Feature` | [OGC-2951](https://linear.app/onegovcloud/issue/OGC-2951) | [31f7bad4ff](https://github.com/onegov/onegov-cloud/commit/31f7bad4ff79d4a43f31d0ba27c6fd7e38112a19)

##### Store zg username field.

`Feature` | [OGC-2951](https://linear.app/onegovcloud/issue/OGC-2951) | [cca2483842](https://github.com/onegov/onegov-cloud/commit/cca24838422179337e3084b3e2a4e8ddb19e0be4)

##### Updates Allowances and various improvements.

- Admin-only attendance editing enforced, permission tests updated
  - Attendance pagination, filters, edit link fixes, bulk-add UI improvements
  - Settlement run filter added
  - 2 allowances bugs fixed, presidential allowance form/model reworked
  - Single parliamentarian export now includes allowances
  - Removed "amtliche Mission" commission type
  - Removed manual JSON import view
  - Email: PAS-specific template (Outlook logo fix), left-aligned logo/footer, admin emails only to active admins
  - DB index added for frequently used queries
  - Translations updated, invalid tests removed, misc error fixes

`Bugfix` | [OGC-2951](https://linear.app/onegovcloud/issue/OGC-2951) | [4d2299faa2](https://github.com/onegov/onegov-cloud/commit/4d2299faa288345c273042eaaa016e7af1299f4a)

### Ris

##### Properly filters inactive members in commissions

This also adds filter options to the view and displays the date range
of each membership in the list.

`Bugfix` | [OGC-3108](https://linear.app/onegovcloud/issue/OGC-3108) | [1e5855c213](https://github.com/onegov/onegov-cloud/commit/1e5855c213224863a883c0af6d60b45f1be241df)

### Tests

##### Switches browser tests from Selenium to Playwright

`Feature` | [OGC-3100](https://linear.app/onegovcloud/issue/OGC-3100) | [f81f59c607](https://github.com/onegov/onegov-cloud/commit/f81f59c607536811d6aba6165f5f7f3115a3b803)

##### Increases robustness of playwright browser tests

This slightly increases the default timeout and re-runs tests that
failed due to a timeout. It also ignore all CMP related console messages
not just the ones at the `WARNING` level for the Feriennet test.

`Bugfix` | [5de85d02dd](https://github.com/onegov/onegov-cloud/commit/5de85d02ddcba368261af458f0017fa500f7f3d8)

### Town6

##### Makes possible values for API query filters machine readable

This also fixes built-in event tags being reported in English instead
of the configured language within the event API.

`Feature` | [OGC-3087](https://linear.app/onegovcloud/issue/OGC-3087) | [a9c22bc940](https://github.com/onegov/onegov-cloud/commit/a9c22bc9403f2a3b76edf20e443ff0e9924d47a1)

## 2026.22

`2026-04-10` | [44e9a3b7d0...9a453a7c5d](https://github.com/OneGov/onegov-cloud/compare/44e9a3b7d0^...9a453a7c5d)

## 2026.21

`2026-04-10` | [cc33ac41df...cc33ac41df](https://github.com/OneGov/onegov-cloud/compare/cc33ac41df^...cc33ac41df)

## 2026.20

No changes since last release

## 2026.19

`2026-04-10` | [1a8da1014a...32712ed32a](https://github.com/OneGov/onegov-cloud/compare/1a8da1014a^...32712ed32a)

### Core

##### Avoids a potential race condition for messages tied to a session

`Bugfix` | [ONEGOV-CLOUD-5DM](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5DM) | [0f65411221](https://github.com/onegov/onegov-cloud/commit/0f654112219f10d9cdccc5ee13328112eeaeda3f)

### Feriennet

##### Update homepage structure for new instances

`Feature` | [1a8da1014a](https://github.com/onegov/onegov-cloud/commit/1a8da1014a39e64b5f59e31f730aed1504b990bf)

##### Make group code optional

Create option to activate and deactivate group codes in the period form

`Feature` | [PRO-931](https://linear.app/projuventute/issue/PRO-931) | [a24cbd1d52](https://github.com/onegov/onegov-cloud/commit/a24cbd1d529f0baa758f3f4b6e53a4fdbee4825b)

##### Volunteers as recipients

Add volunteers with different states as options for message recipients

`Feature` | [PRO-1421](https://linear.app/projuventute/issue/PRO-1421) | [9226adf192](https://github.com/onegov/onegov-cloud/commit/9226adf192e86e0d2f02d2cb1e01e64945266524)

##### Fixes potential crash in personal attendee views

This also makes the `Personal` access restriction on `Attendee` more
robust by baking it into the security rules.

`Bugfix` | [ONEGOV-CLOUD-5DN](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-5DN) | [0a198f0d52](https://github.com/onegov/onegov-cloud/commit/0a198f0d5281d400f1254877309ea7ef1f050e82)

### Org

##### Adds an optional parent resource to reservation resources

Parent resources will be blocked by children and vice versa, but the
children don't block each other.

`Feature` | [OGC-2580](https://linear.app/onegovcloud/issue/OGC-2580) | [ea165dbeae](https://github.com/onegov/onegov-cloud/commit/ea165dbeae1af7d3f702eddaecb6b234e612ec24)

##### Improves robustness of `reject` view for reservations

Previously it was possible to accidentally reject all reservations if
a link was clicked multiple times or the ticket was opened in multiple
tabs.

`Bugfix` | [OGC-3072](https://linear.app/onegovcloud/issue/OGC-3072) | [d1fdb2ca8f](https://github.com/onegov/onegov-cloud/commit/d1fdb2ca8ff9806ba15941a2e5c559049267d744)

##### Fixes copy paste on views that make use of `NewsCollection`

`Bugfix` | [ONEGOV-CLOUD-482](https://seantis-gmbh.sentry.io/issues/?query=ONEGOV-CLOUD-482) | [916f5bec09](https://github.com/onegov/onegov-cloud/commit/916f5bec09c90abf8f497a27256b3bc2d36656f4)

### Pas

##### Refactor `hourly_user_account_sync` to run directly after import.

`Feature` | [66696474ab](https://github.com/onegov/onegov-cloud/commit/66696474aba458a8a43963a5388ddd663bad9392)

##### Make import more resilient if 0 records fetched.

`Bugfix` | [7650a01981](https://github.com/onegov/onegov-cloud/commit/7650a0198179423809fd11ccc980440fa1f40f37)

### Town6

##### Fixes rendering of person organisations in search results

`Bugfix` | [OGC-3074](https://linear.app/onegovcloud/issue/OGC-3074) | [dee62b0f5f](https://github.com/onegov/onegov-cloud/commit/dee62b0f5f21f26b7a10660465d30f70d8c806e4)

### Translator Direcory

##### `operation_comments` is now member visible.

`Feature` | [OGC-3065](https://linear.app/onegovcloud/issue/OGC-3065) | [1da4c06a3c](https://github.com/onegov/onegov-cloud/commit/1da4c06a3cbdc0b8ca747ad9911e21611f82c36c)

##### Adds a view test for `operation_comments`.

`Feature` | [OGC-3065](https://linear.app/onegovcloud/issue/OGC-3065) | [0dac70f4c5](https://github.com/onegov/onegov-cloud/commit/0dac70f4c5a8b84f76c2e143390e348abfbf22e0)

## 2026.18

`2026-03-27` | [165b8b17d3...72b3b75960](https://github.com/OneGov/onegov-cloud/compare/165b8b17d3^...72b3b75960)

### Core

##### Extend json directive adding CORS header for GET and HEAD requests

`Feature` | [OGC-2988](https://linear.app/onegovcloud/issue/OGC-2988) | [fb30809189](https://github.com/onegov/onegov-cloud/commit/fb308091891cbe22ae4e73bf84ce2c75ada9eb1e)

### Org

##### Adds missing `connect-src` for the Plausible analytics provider

`Bugfix` | [OGC-3067](https://linear.app/onegovcloud/issue/OGC-3067) | [165b8b17d3](https://github.com/onegov/onegov-cloud/commit/165b8b17d3f3a09d27c00e92493a213a135f63e3)

##### Fix href rendering False when use_links is falsy in occurrence list macro (event ticket)

This ensures the template doesn’t output href="False"

`Bugfix` | [NONE](#NONE) | [4a8cf6ef55](https://github.com/onegov/onegov-cloud/commit/4a8cf6ef551d41705541ded7b9f06df47b089696)

### Pas

##### Use cert in requests.

`Feature` | [OGC-2087](https://linear.app/onegovcloud/issue/OGC-2087) | [03edb4cd38](https://github.com/onegov/onegov-cloud/commit/03edb4cd38e4b40bcfc4a397f52c2375572ed6af)

##### Use an unified dropdown for allowances.

`Bugifx` | [fafafdfa75](https://github.com/onegov/onegov-cloud/commit/fafafdfa75b1f7c50eb2fe2558a2a4df8b94cfaa)

## 2026.17

`2026-03-26` | [7cf450189b...14012932b0](https://github.com/OneGov/onegov-cloud/compare/7cf450189b^...14012932b0)

### Agency

##### Eagerly load parent property for API calls, fixing n+1 query issue

`Feature` | [NONE](#NONE) | [7120cda5e0](https://github.com/onegov/onegov-cloud/commit/7120cda5e0be5623a5e4d72d416067a13b4183bc)

### Core

##### Upgrades to Python 3.14

`Feature` | [OGC-3038](https://linear.app/onegovcloud/issue/OGC-3038) | [585abf6c8d](https://github.com/onegov/onegov-cloud/commit/585abf6c8d91f8e4cda709bac2970bf0d146b32d)

##### Makes `do/translate` compatible with Python 3.14

This also involved updating to Lingua 4.16.2, which meant we
had to slightly change our code in some places, so `pot-create`
doesn't crash and correctly picks up all the translation strings.



Co-authored-by: David Salvisberg <david.salvisberg@seantis.ch>

`Bugfix` | [OGC-3063](https://linear.app/onegovcloud/issue/OGC-3063) | [d79d07a156](https://github.com/onegov/onegov-cloud/commit/d79d07a156cb0aa90060c44f352e0d1fd5ff0f76)

### Event

##### Adds created column to event export data

`Feature` | [OGC-2992](https://linear.app/onegovcloud/issue/OGC-2992) | [2ecd43949a](https://github.com/onegov/onegov-cloud/commit/2ecd43949a8a83a3a80a1598a631c3d78512d945)

##### Switches new source filter to a prefix filter

When we import events we always store source as a combination of
a prefix followed by the original id, so only allowing the entire
source for filtering is not helpful. Instead we now filter by prefix.

`Bugfix` | [OGC-3021](https://linear.app/onegovcloud/issue/OGC-3021) | [38f35221d7](https://github.com/onegov/onegov-cloud/commit/38f35221d72cfea84bd6fb3d8f3c23ee07d913cf)

### Feriennet

##### New recipient group

Add two new recipient groups:
-  Organisers without occasions
-  Users with attendees that have no wishes or bookings

`Feature` | [PRO-1448](https://linear.app/projuventute/issue/PRO-1448) | [2a84801580](https://github.com/onegov/onegov-cloud/commit/2a84801580476237cc4fdd4d6014f3b2aaf4a7bb)

### Form

##### Raise error for nested field set definitions (as they are currently not supported)

`Feature` | [OGC-3033](https://linear.app/onegovcloud/issue/OGC-3033) | [defee57c92](https://github.com/onegov/onegov-cloud/commit/defee57c9278dbd50e09010aef4f6007c70cedf3)

### Landsgemeinde

##### Adds breadcrumbs to search results

`Feature` | [OGC-2880](https://linear.app/onegovcloud/issue/OGC-2880) | [4cdba419d4](https://github.com/onegov/onegov-cloud/commit/4cdba419d4d4566892d0251eaf1dca7ae1f220c2)

### Org

##### Fixes potential `KeyError` scenarios related to Kaba configuration

`Bugfix` | [4514a09db0](https://github.com/onegov/onegov-cloud/commit/4514a09db0093b5e72d32f996cbe92cf0c3b172d)

##### Fixes a rare edge-case in auto-accepting reservation tickets

`Bugfix` | [892ce12d82](https://github.com/onegov/onegov-cloud/commit/892ce12d824da9161def7644f02cf5502a42b669)

##### Fixes crash in tickets views for invalid owner filter

`Bugfix` | [4a3efcc072](https://github.com/onegov/onegov-cloud/commit/4a3efcc0721cb8ce975635e192ee15335b7e291b)

### Pas

##### SAML2 login for parliamentarians.

`Feature` | [OGC-2725](https://linear.app/onegovcloud/issue/OGC-2725) | [a6288c0b68](https://github.com/onegov/onegov-cloud/commit/a6288c0b6825e97ff522db838fb7ae3a7731302e)

##### Add allowances.

`Feature` | [OGC-2950](https://linear.app/onegovcloud/issue/OGC-2950) | [c5e2589e74](https://github.com/onegov/onegov-cloud/commit/c5e2589e741d626e1de2e3708aec9646de06b585)

##### Export pdf improvements, add logo and change margin.

`Bugfix` | [OGC-2949](https://linear.app/onegovcloud/issue/OGC-2949) | [de747b62ff](https://github.com/onegov/onegov-cloud/commit/de747b62ffdc10d2c5e4a295650627a711a55d76)

##### Simplify KUB config lookup, silently skip if unconfigured.

`Bugfix` | [ba58bae5b7](https://github.com/onegov/onegov-cloud/commit/ba58bae5b7bbd4f884faaea894c190b874823641)

### Search

##### Add breadcrumbs to search results in order to provide more context

`Feature` | [OGC-2880](https://linear.app/onegovcloud/issue/OGC-2880) | [7cf450189b](https://github.com/onegov/onegov-cloud/commit/7cf450189b6cbb427be146fa413946df840eafe5)

### Translator Direcory

##### Make `operation_comments` editor visible field.

`Feature` | [OGC-3065](https://linear.app/onegovcloud/issue/OGC-3065) | [8bde6add9a](https://github.com/onegov/onegov-cloud/commit/8bde6add9a2e2b4ab48a11e6d2d8c2e4bf0019bd)

### User

##### Adds an `ensure_user` callback to modify login-system behavior

`Feature` | [OGC-3049](https://linear.app/onegovcloud/issue/OGC-3049) | [c690d7d4c7](https://github.com/onegov/onegov-cloud/commit/c690d7d4c74fddda585a17ec6e975ed4ac7f2e5c)

## 2026.16

`2026-03-18` | [f6448a504b...2ed1e9db67](https://github.com/OneGov/onegov-cloud/compare/f6448a504b^...2ed1e9db67)

### Landsgemeinde

##### Fixes drafts being publicly visible and accessible

`Bugfix` | [OGC-3040](https://linear.app/onegovcloud/issue/OGC-3040) | [2d2f7e1f80](https://github.com/onegov/onegov-cloud/commit/2d2f7e1f80b6dffb4efdae87a32685691d580b2d)

## 2026.15

`2026-03-17` | [97194afd57...36363b5db9](https://github.com/OneGov/onegov-cloud/compare/97194afd57^...36363b5db9)

### Org

##### Extends events API endpoint with filters

`Feature` | [OGC-3021](https://linear.app/onegovcloud/issue/OGC-3021) | [97194afd57](https://github.com/onegov/onegov-cloud/commit/97194afd578684e3eb5b3d04515714a22fdc8146)

## 2026.14

`2026-03-17` | [6ea1066d5b...1ada718257](https://github.com/OneGov/onegov-cloud/compare/6ea1066d5b^...1ada718257)

### Agency

##### New UI

New UI using foundation 6.

`Feature` | [OGC-2853](https://linear.app/onegovcloud/issue/OGC-2853) | [94219e1eb3](https://github.com/onegov/onegov-cloud/commit/94219e1eb32f30d5e4e276423b9bc2df91c3d4c1)

### Api

##### Adds html link to person, agency and memebership

`Feature` | [OGC-2989](https://linear.app/onegovcloud/issue/OGC-2989) | [312ae338e4](https://github.com/onegov/onegov-cloud/commit/312ae338e44a44a9e228ef508933700f5a0a15c7)

### Form

##### Improve `formcoder` prompt

`Feature` | [OGC-2974](https://linear.app/onegovcloud/issue/OGC-2974) | [cf2d9f6198](https://github.com/onegov/onegov-cloud/commit/cf2d9f619821ca91123f532f065e2ee023c5f3c5)

## 2026.13

`2026-03-13` | [7bcfbc7ca6...bcc04abfb1](https://github.com/OneGov/onegov-cloud/compare/7bcfbc7ca6^...bcc04abfb1)

### Core

##### Upgrades to Python 3.12

`Feature` | [OGC-1604](https://linear.app/onegovcloud/issue/OGC-1604) | [1fa7d9f2a5](https://github.com/onegov/onegov-cloud/commit/1fa7d9f2a5f0d4e64cb1f3a7368c97b5650be939)

### Election-Day

##### Explicitly imports and stores number of received votes.

For complex votes the number of invalid and (completely) empty ballots
may not be mapped to the individual results so that the number of
received votes cannot be derived from the other numbers.

`Feature` | [OGC-3011](https://linear.app/onegovcloud/issue/OGC-3011) | [7bcfbc7ca6](https://github.com/onegov/onegov-cloud/commit/7bcfbc7ca699804c3e98d144b491937a5a54588e)

### Form

##### Fixes form code parser incorrectly escaping help messages

`Bugfix` | [OGC-3015](https://linear.app/onegovcloud/issue/OGC-3015) | [cb526a472a](https://github.com/onegov/onegov-cloud/commit/cb526a472af0e5b12292d00db155ae776d6a3f05)

### Org

##### Increase ticket message limit.

`Feature` | [OGC-2542](https://linear.app/onegovcloud/issue/OGC-2542) | [85c3225a40](https://github.com/onegov/onegov-cloud/commit/85c3225a409ca9acbc3fbd45c59fe13cb783cc24)

##### Fixes reservation export being empty.

`Bugfix` | [OGC-3008](https://linear.app/onegovcloud/issue/OGC-3008) | [69b7867648](https://github.com/onegov/onegov-cloud/commit/69b78676487574b8d3021e335042ab351690c9cf)

##### Removes "Item(s)" text in mails for numeric fields

This text only really made sense for a small subset of numeric fields,
if this pops up again as a feature request, we should extend formcode
instead with an optional unit label for numeric fields.

`Bugfix` | [OGC-3023](https://linear.app/onegovcloud/issue/OGC-3023) | [926add3838](https://github.com/onegov/onegov-cloud/commit/926add3838b1a9ea0ef2fabbffb1e12fb8a0cb09)

##### Fixes arbitrary files showing up in the photoalbum image selection

`Bugfix` | [OGC-3024](https://linear.app/onegovcloud/issue/OGC-3024) | [9c86521d9d](https://github.com/onegov/onegov-cloud/commit/9c86521d9dae64cefda9079b6f84ada30ebbd32a)

##### Fixes arbitrary files showing up in the file picker

`Bugfix` | [eb7e22c5f0](https://github.com/onegov/onegov-cloud/commit/eb7e22c5f01fac1fd2e80dea543e218e9dab1f79)

##### Hardens a couple of other file queries against incorrect file types

`Bugfix` | [efb439261e](https://github.com/onegov/onegov-cloud/commit/efb439261e24fd20ba9811c41898958509137112)

##### Fixes re-publishing a withdrawn event from its ticket

`Bugfix` | [OGC-3002](https://linear.app/onegovcloud/issue/OGC-3002) | [cb9d4cf060](https://github.com/onegov/onegov-cloud/commit/cb9d4cf060099b177400dc3e311fb79ce22fa69f)

### Pas

##### Fixes file download permissions for parliamentarians.

`Bugfix` | [OGC-2942](https://linear.app/onegovcloud/issue/OGC-2942) | [d4837e64ac](https://github.com/onegov/onegov-cloud/commit/d4837e64ac88a4b397b11144c96b6ec2987cba63)

### Photoalbum

##### Remove error message for non images, simplify template

`Bugfix` | [OGC-2997](https://linear.app/onegovcloud/issue/OGC-2997) | [495848763e](https://github.com/onegov/onegov-cloud/commit/495848763e51813113a9485f8ff7c1ef8989b075)

### Settings

##### Remove migrate links from settings view

`Feature` | [OGC-3003](https://linear.app/onegovcloud/issue/OGC-3003) | [61936f3248](https://github.com/onegov/onegov-cloud/commit/61936f3248d8c78f146f927846c13bf5e65a6635)

## 2026.12

`2026-03-09` | [69ffe869b2...6ed90f787e](https://github.com/OneGov/onegov-cloud/compare/69ffe869b2^...6ed90f787e)

### Feriennet

##### Text change and infopanel

Changed "attendees" to "carpool contacts" and added an infopanel for clarification .

`Feature` | [PRO-1494](https://linear.app/projuventute/issue/PRO-1494) | [3355fe7af8](https://github.com/onegov/onegov-cloud/commit/3355fe7af82fd96d6bd3db6abad27300941ba14a)

### Form

##### Change form code link to docs.admin.digital

`Feature` | [OGC-3006](https://linear.app/onegovcloud/issue/OGC-3006) | [f34cdb6767](https://github.com/onegov/onegov-cloud/commit/f34cdb67673d44ca00041b8b4a92a8a40400bf95)

##### Adds AI support to generate form code

`Feature` | [OGC-2974](https://linear.app/onegovcloud/issue/OGC-2974) | [85f5f3af5e](https://github.com/onegov/onegov-cloud/commit/85f5f3af5ed3a8aa9a929eec5d0dd37a71e852ad)

### Org

##### Fixes potential float underflow error in search query

`Bugfix` | [1cf45d9254](https://github.com/onegov/onegov-cloud/commit/1cf45d9254177f8d90898943c977e83c9bad906c)

### Pas

##### Makes the label more clear that it's decimal hours input.

`Feature` | [2b7c50efd3](https://github.com/onegov/onegov-cloud/commit/2b7c50efd36752842aace6e267c162577678a7a8)

##### Send email if a commission finalized.

`Feature` | [OGC-2941](https://linear.app/onegovcloud/issue/OGC-2941) | [8bd5c50179](https://github.com/onegov/onegov-cloud/commit/8bd5c50179a3a36d954fb93e449cc839fc29443d)

##### Reduce log level to prevent sentry spam.

`Bugfix` | [b0a97bfa13](https://github.com/onegov/onegov-cloud/commit/b0a97bfa13d4b7ae94400731ce96eeec6f9e84d4)

##### Fixes two minor issues in export.

`Bugfix` | [OGC-3005](https://linear.app/onegovcloud/issue/OGC-3005) | [0b252fd439](https://github.com/onegov/onegov-cloud/commit/0b252fd439b1de873aedc853e24475d29123949a)

### Payment

##### Fix sqlalchemy 2.0 loader path strictness for payment batch-set

Fixes sentry: https://seantis-gmbh.sentry.io/issues/7294132496

`Bugfix` | [NONE](#NONE) | [3cb3d433fa](https://github.com/onegov/onegov-cloud/commit/3cb3d433faf5f5651bbbe8e7421c0dba56eed00d)

### Photoalbum

##### Fix missing size attribute for grid mode

`Bugfix` | [OGC-2997](https://linear.app/onegovcloud/issue/OGC-2997) | [0d16f99784](https://github.com/onegov/onegov-cloud/commit/0d16f9978420611168fe9d6b298da396bbdeb909)

### Ris

##### Fix wrong translation for political party

`Bugfix` | [OGC-2994](https://linear.app/onegovcloud/issue/OGC-2994) | [dce46c6fb0](https://github.com/onegov/onegov-cloud/commit/dce46c6fb064c0774b6ba02a0ab363b46a5837aa)

### Tests

##### Fix leap year issue in test

Replace freeze_time with date.today as both Python and SQL expression agree on ages

`Bugfix` | [NONE](#NONE) | [5e9f8c21d2](https://github.com/onegov/onegov-cloud/commit/5e9f8c21d2804c0ca99e68f2e2ea691982646ed4)

## 2026.11

`2026-02-27` | [f5feeeea66...c8c42347ea](https://github.com/OneGov/onegov-cloud/compare/f5feeeea66^...c8c42347ea)

### Feriennet

##### Show error if file cannot be displayed in photo album

`Feature` | [OGC-2976](https://linear.app/onegovcloud/issue/OGC-2976) | [6730b8d860](https://github.com/onegov/onegov-cloud/commit/6730b8d860436c2d1ebfeea74f43ea2c0b95ae8e)

##### Fix period info

Show wishlist info not only when wishlist phase is active

`Bugfix` | [PRO-1487](https://linear.app/projuventute/issue/PRO-1487) | [33fe463c48](https://github.com/onegov/onegov-cloud/commit/33fe463c48b1ccfef78a3d9520414e6365ad02ac)

##### Prevent photoalbum and photoalbum overview from crashing due to missing size attribute (e.g. video)

This is just an intermediate step. We may need to handle different file types in albums differently

`Bugfix` | [OGC-2976](https://linear.app/onegovcloud/issue/OGC-2976) | [31a6fed7c2](https://github.com/onegov/onegov-cloud/commit/31a6fed7c27933281242b1bc0490da68a6bf695d)

### Org

##### Adds a change username function for admins

Changing usernames is only allowed for users that are not sourced from
an external login provider and if the current admin user has either a
Yubikey or TOTP second factor configured (mTAN is not yet supported).

This also adds a CLI command to change usernames, which can be utilized
in all applications, not just Org.

`Feature` | [OGC-2532](https://linear.app/onegovcloud/issue/OGC-2532) | [4b4467c068](https://github.com/onegov/onegov-cloud/commit/4b4467c068fe9add20957ecde58e2443a941ba87)

##### Makes `OrgRequest.current_user` more robust

With SQLAlchemy 2.0 it is possible for the `User` object to become
detached, which can result in errors if we try to access a deferred
attribute later on.

`Bugfix` | [47bf5c3bd0](https://github.com/onegov/onegov-cloud/commit/47bf5c3bd0cf87baa1bcf1f9b57c8e7f86616421)

##### Fixes inverted condition in allocation display

`Bugfix` | [OGC-2984](https://linear.app/onegovcloud/issue/OGC-2984) | [17e9addabd](https://github.com/onegov/onegov-cloud/commit/17e9addabde93d74f60661976585c15f3e067cd7)

### Pas

##### Fixes an issue with comma in filename on windows.

`Bugfix` | [NONE](#NONE) | [64908b60ac](https://github.com/onegov/onegov-cloud/commit/64908b60ac0b0ef184d62d8181a096c378aef130)

##### Make sure address fits in letter.

`Bugfix` | [NONE](#NONE) | [0d478902be](https://github.com/onegov/onegov-cloud/commit/0d478902beda550c5cd7f8c9e4d11acfbcd31b57)

##### Display the true value for plenary session.

`Bugfix` | [NONE](#NONE) | [7fac7accd6](https://github.com/onegov/onegov-cloud/commit/7fac7accd61a164d84ad6ae71f6129d9b327eec2)

##### Round to two decimal places.

`Bugfix` | [74859ffcc8](https://github.com/onegov/onegov-cloud/commit/74859ffcc85a968c0d6df2fcca99222bbf82863d)

### Town6

##### Remove searchbar in empty slider

Don't display the searchbar if there are no images in the slider

`Other` | [f5feeeea66](https://github.com/onegov/onegov-cloud/commit/f5feeeea66ccc9ff407fc3008f434afbde8eabb5)

### Wab

##### Handle invalid polling day date

`Feature` | [OGC-2785](https://linear.app/onegovcloud/issue/OGC-2785) | [3d0b3fe3d4](https://github.com/onegov/onegov-cloud/commit/3d0b3fe3d4c4a1e5db126e8122a64214260c8393)

##### Prevent cli update archived results for development and staging

As `official_host` is not set for development and staging, cli `upload-archived-results` may cause duplicates when uploading new results due to different urls.

`Feature` | [OGC-2978](https://linear.app/onegovcloud/issue/OGC-2978) | [34820b252c](https://github.com/onegov/onegov-cloud/commit/34820b252c306342d9defa6f2f38bbf4d3fcdb48)

## 2026.10

`2026-02-20` | [0388161dc8...007adfdc2d](https://github.com/OneGov/onegov-cloud/compare/0388161dc8^...007adfdc2d)

### Feriennet

##### Add contact form, photoalbums and volunteer to main menu

Add link to the first form in form colleciton, link to photoalbums and link to volunteer activity list to the navigation.

`Feature` | [PRO-1468](https://linear.app/projuventute/issue/PRO-1468) | [0388161dc8](https://github.com/onegov/onegov-cloud/commit/0388161dc8e346c12a8c350c7ca9d16b5601d5ac)

### Org

##### Ensure mime type validation on file upload fields in form code

`Feature` | [OGC-2738](https://linear.app/onegovcloud/issue/OGC-2738) | [ff77bff6b9](https://github.com/onegov/onegov-cloud/commit/ff77bff6b96074d7c5ce5a85d7a50c818287176f)

### Wab

##### Improve error handling for xml file upload

`Bugfix` | [OGC-2785](https://linear.app/onegovcloud/issue/OGC-2785) | [673622456d](https://github.com/onegov/onegov-cloud/commit/673622456dfe01f640bab2527068fa659acae899)

## 2026.9

`2026-02-19` | [01dce7374a...3042c5af71](https://github.com/OneGov/onegov-cloud/compare/01dce7374a^...3042c5af71)

### Core

##### Upgrades to SQLAlchemy 2.0

`Feature` | [OGC-2945](https://linear.app/onegovcloud/issue/OGC-2945) | [dea56b3a58](https://github.com/onegov/onegov-cloud/commit/dea56b3a588dcccaada62728638773f5bdfb967b)

### Feriennet

##### Update homepage template

`Feature` | [65a5d96515](https://github.com/onegov/onegov-cloud/commit/65a5d965159661bea145f415ffdbc3cd6639206d)

##### Fix problem with selecting user for manual booking

- The dropdown for the users now pre-selects the correct user again.
- The users are now displayed correctly again and can be selected

`Bugfix` | [PRO-1481](https://linear.app/projuventute/issue/PRO-1481) | [574e4844b6](https://github.com/onegov/onegov-cloud/commit/574e4844b6e79a980688a40b82bbafedebaf89ff)

##### Fix problem with volunteer list

Newly loaded activity needs could not be added to the volunteers list

`Bugfix` | [PRO-1480](https://linear.app/projuventute/issue/PRO-1480) | [8a1f72e2ac](https://github.com/onegov/onegov-cloud/commit/8a1f72e2ac3ab1476626427ce186b2479be65af9)

### Pas

##### Add bulk operations for shortest meeting.

`Feature` | [OGC-2941](https://linear.app/onegovcloud/issue/OGC-2941) | [3b7d41a6c8](https://github.com/onegov/onegov-cloud/commit/3b7d41a6c85dc095915d6f7659e6099ad2a6a7c7)

##### Granular improvements based on feedback.

`Feature` | [OGC-2941](https://linear.app/onegovcloud/issue/OGC-2941) | [51ed0825eb](https://github.com/onegov/onegov-cloud/commit/51ed0825eb506b72922902e286a2e08a95b7f7a8)

### Town 6

##### Fix form size when files are attached

`Bugfix` | [OGC-2908](https://linear.app/onegovcloud/issue/OGC-2908) | [01dce7374a](https://github.com/onegov/onegov-cloud/commit/01dce7374a84d28bce8f9950164d14c6c7f295da)

## 2026.8

`2026-02-17` | [56a0169055...e39ad8b3da](https://github.com/OneGov/onegov-cloud/compare/56a0169055^...e39ad8b3da)

## 2026.7

`2026-02-17` | [f20e7fc393...2189bbd8f8](https://github.com/OneGov/onegov-cloud/compare/f20e7fc393^...2189bbd8f8)

### Feriennet

##### Resolves n+1 queries for homepage

Sentry examples:

    https://seantis-gmbh.sentry.io/issues/trace/0c49d7a3f0314d11acec7a2859f47232/
    https://seantis-gmbh.sentry.io/issues/trace/72578e382105402aac1ef2a6c37e056b/

`Performance` | [NONE](#NONE) | [f20e7fc393](https://github.com/onegov/onegov-cloud/commit/f20e7fc393a11557e862c93cb95e64486c43d04d)

## 2026.6

`2026-02-16` | [0a4012edd8...f7481046ca](https://github.com/OneGov/onegov-cloud/compare/0a4012edd8^...f7481046ca)

### Directories

##### Improves description for map configuration

Replaces word `coordinate` with `map` to explain what really happens.

`Feature` | [OGC-2883](https://linear.app/onegovcloud/issue/OGC-2883) | [cde5e5f3f8](https://github.com/onegov/onegov-cloud/commit/cde5e5f3f87be6fd77b1a1a85afd909d0d42f51a)

### Electionday

##### Improve layout for proposal, counterproposal and tie-breaker

`Feature` | [OGC-2850](https://linear.app/onegovcloud/issue/OGC-2850) | [872c94297d](https://github.com/onegov/onegov-cloud/commit/872c94297df645929aa115ff019ff7216a04da44)

##### Fix missing indent if no results for complex vote

`Bugfix` | [OGC-2850](https://linear.app/onegovcloud/issue/OGC-2850) | [d10d4b7cd6](https://github.com/onegov/onegov-cloud/commit/d10d4b7cd6604edb9110e8c4fa3bcf27e4287462)

### Org

##### Adds icon to vat settings menu

`Bugfix` | [OGC-2917](https://linear.app/onegovcloud/issue/OGC-2917) | [11aaf9700b](https://github.com/onegov/onegov-cloud/commit/11aaf9700b6f45ad7c791ca37d536827172ce5d5)

### Town6

##### Fix bug in datetime selection

`Bugfix` | [PRO-1478](https://linear.app/projuventute/issue/PRO-1478) | [0a4012edd8](https://github.com/onegov/onegov-cloud/commit/0a4012edd806ba1f1cb46d471f460484984e8368)

##### Fix Dashboard in case of unavailable web statistics

`Bugfix` | [NONE](#NONE) | [d48491fc95](https://github.com/onegov/onegov-cloud/commit/d48491fc9579ef5336d7553261e0ddc1dce23ff2)

## 2026.5

`2026-02-10` | [7178b5005b...c93df57ee5](https://github.com/OneGov/onegov-cloud/compare/7178b5005b^...c93df57ee5)

**Upgrade hints**
- onegov-election-day --select /onegov_election_day/gr update-archived-results
### Core

##### Prepares for SQLAlchemy 2.0 upgrade

`Feature` | [OGC-2944](https://linear.app/onegovcloud/issue/OGC-2944) | [ea2ef0eb7f](https://github.com/onegov/onegov-cloud/commit/ea2ef0eb7ff6e9162e3b935ae7fcaf98c736e2eb)

### Feriennet

##### Period display bugfix

`Bugfix` | [OGC-1467](https://linear.app/onegovcloud/issue/OGC-1467) | [111eac326b](https://github.com/onegov/onegov-cloud/commit/111eac326b77d44da6c0d757c66c78fab9c0e3b0)

### Landsgemeinde

##### Allows refining search results with a date range

All relevant content types now use the assembly date as their reference
date in the search index.

`Feature` | [OGC-2909](https://linear.app/onegovcloud/issue/OGC-2909) | [65746148d2](https://github.com/onegov/onegov-cloud/commit/65746148d202c25738e79cc3c53d3b5505fad893)

### Org

##### Avoids confusion by sometimes hiding the availability text

Allocations that are in the past or no longer/not yet available
because they're outside the registration window would previously
sometimes say that they're available, or partly available, even
though they can't be reserved. Since the reason for why they're
currently unavailable can be a bit contrived, it's better to not
display anything at all. Customers will still get a clear explanation
when they try to reserve these slots.

`Feature` | [OGC-2334](https://linear.app/onegovcloud/issue/OGC-2334) | [0e575db9cc](https://github.com/onegov/onegov-cloud/commit/0e575db9cc7662715f58093221e2e277638d1119)

##### Fixes CSP for Stripe/Datatrans payments

`Bugfix` | [OGC-2948](https://linear.app/onegovcloud/issue/OGC-2948) | [ccf901324f](https://github.com/onegov/onegov-cloud/commit/ccf901324faef9bf73bb66b4fc3021108fa34513)

##### Fixes blocker created with no reason being set to `null`

`Bugfix` | [OGC-2954](https://linear.app/onegovcloud/issue/OGC-2954) | [28fb8697dc](https://github.com/onegov/onegov-cloud/commit/28fb8697dccb64c642a3529803f04c2578d90f6e)

##### Fixes regression in `send_ticket_mail`

`Bugfix` | [OGC-2960](https://linear.app/onegovcloud/issue/OGC-2960) | [d983f55617](https://github.com/onegov/onegov-cloud/commit/d983f556171c49d87100825928628af424d2cd8a)

### Town 6

##### Searchbar on homepage slider and video

`Feature` | [OGC-2790](https://linear.app/onegovcloud/issue/OGC-2790) | [5fa5d7056e](https://github.com/onegov/onegov-cloud/commit/5fa5d7056e2a0d9c74cf9dfd57e3f274f3494dc8)

### Town6

##### Fix display bug of images

`Bugfix` | [OGC-2901](https://linear.app/onegovcloud/issue/OGC-2901) | [93b61635fa](https://github.com/onegov/onegov-cloud/commit/93b61635fad07090fb0195ff74312b0c52be0c2d)

### Wab

##### Show proposal, counterproposal and tie-breaker results separately for complex votes

`Feature` | [OGC-2850](https://linear.app/onegovcloud/issue/OGC-2850) | [435dbf9ae8](https://github.com/onegov/onegov-cloud/commit/435dbf9ae8c85197e60d213591ce0a11b90fa5d4)

## 2026.4

`2026-01-30` | [574f21d1c1...195a697ab3](https://github.com/OneGov/onegov-cloud/compare/574f21d1c1^...195a697ab3)

### Directory

##### Fix directory migration crash when renaming option labels

`Bugfix` | [OGC-2353](https://linear.app/onegovcloud/issue/OGC-2353) | [6bbe21e2a0](https://github.com/onegov/onegov-cloud/commit/6bbe21e2a0647bcbb428908d5aee663a9dc8a7b2)

### Org

##### Replaces data-attributes that triggered a call of `eval`

This means we no longer have any views where we have to add a narrow
`unsafe-eval` exception to the CSP, in order to make things work.

`Feature` | [OGC-2916](https://linear.app/onegovcloud/issue/OGC-2916) | [24b52c862e](https://github.com/onegov/onegov-cloud/commit/24b52c862e06d2097c85848194445f5ec8304ad2)

### Page

##### Improve iframe domain validation to for configured domains.

Right split trailing slashes from configured domains prior comparison

`Feature` | [OGC-2940](https://linear.app/onegovcloud/issue/OGC-2940) | [005ce6fc34](https://github.com/onegov/onegov-cloud/commit/005ce6fc34f25b27cfaaa05d14cc8e4c736dc48a)

### Pas

##### Validate attendance to be within a settlement run.

`Bugfix` | [OGC-2848](https://linear.app/onegovcloud/issue/OGC-2848) | [9762773489](https://github.com/onegov/onegov-cloud/commit/97627734897050e2435e9a2d0622a3e66af017d0)

##### Ensure finalized attendance for commission.

`Bugfix` | [OGC-2845](https://linear.app/onegovcloud/issue/OGC-2845) | [58d94c5689](https://github.com/onegov/onegov-cloud/commit/58d94c568988d3748aa184372b1ee755ac0c858a)

## 2026.3

`2026-01-29` | [e17f907a3b...742db7bad0](https://github.com/OneGov/onegov-cloud/compare/e17f907a3b^...742db7bad0)

### Feriennet

##### Banner

`Feature` | [PRO-1474](https://linear.app/projuventute/issue/PRO-1474) | [09587de5de](https://github.com/onegov/onegov-cloud/commit/09587de5dec6f8da0f64717cc926937b4a535983)

### Org

##### Adds a resource switcher to the occupancy view

`Feature` | [OGC-2873](https://linear.app/onegovcloud/issue/OGC-2873) | [3943814f00](https://github.com/onegov/onegov-cloud/commit/3943814f00d40378b65be76af3100f4f9ec34114)

##### Adds an utilization stats button to the occupancy view

`Feature` | [OGC-2062](https://linear.app/onegovcloud/issue/OGC-2062) | [0baff1be97](https://github.com/onegov/onegov-cloud/commit/0baff1be97f0105c4f9fb3fdb37c292a93e91350)

##### Adds missing access hints in boardlets

`Bugfix` | [cd3d24431a](https://github.com/onegov/onegov-cloud/commit/cd3d24431a59ab8edde4049e50eb5b8ba5decb51)

##### Resolve fixme for TagField

`Bugfix` | [92b85f250f](https://github.com/onegov/onegov-cloud/commit/92b85f250f0f9cd3d0101ed082ff9d057c3a43bf)

##### Fixes reservation blockers for non-partly available allocations

`Bugfix` | [OGC-2937](https://linear.app/onegovcloud/issue/OGC-2937) | [92064770d5](https://github.com/onegov/onegov-cloud/commit/92064770d54e48997a5d471a859def6ab336f022)

### Search

##### Adds it_ch to used locales for Org and Town6

`Feature` | [OGC-2931](https://linear.app/onegovcloud/issue/OGC-2931) | [138cf9df78](https://github.com/onegov/onegov-cloud/commit/138cf9df78942706cddb5c1f7a55cb373d3cb59e)

### Town6

##### Allow to copy newsletter.

`Feature` | [OGC-1663](https://linear.app/onegovcloud/issue/OGC-1663) | [9af1fd1d74](https://github.com/onegov/onegov-cloud/commit/9af1fd1d74a7297f6314e7c093b0363220e399fc)

## 2026.2

`2026-01-23` | [7fe7cf163c...2f191d9543](https://github.com/OneGov/onegov-cloud/compare/7fe7cf163c^...2f191d9543)

### Core

##### Upgrades SQLAlchemy to version 1.4

`Feature` | [OGC-15](https://linear.app/onegovcloud/issue/OGC-15) | [7fe7cf163c](https://github.com/onegov/onegov-cloud/commit/7fe7cf163c340b75a7d5d99b18a07cd6ecd74dd1)

### Town6

##### Change background-size from cover to contain for image display.

`Bugfix` | [OGC-2867](https://linear.app/onegovcloud/issue/OGC-2867) | [8687186243](https://github.com/onegov/onegov-cloud/commit/86871862437fff784be55c4d0b4e607d45f8ff3a)

##### Increases robustness if underlying pdf of form doesn't exist.

`Bugfix` | [OGC-2922](https://linear.app/onegovcloud/issue/OGC-2922) | [1314f1bdf8](https://github.com/onegov/onegov-cloud/commit/1314f1bdf83b0fa65528bc9a2b5ed1e8436047e0)

## 2026.1

`2026-01-16` | [93d40ac5bd...b829bbf934](https://github.com/OneGov/onegov-cloud/compare/93d40ac5bd^...b829bbf934)

### Api

##### Extends standard Collection+JSON with a couple of meta properties

This provides additional context to users of the API, what each endpoint
contains.

`Feature` | [OGC-2912](https://linear.app/onegovcloud/issue/OGC-2912) | [68dd72486c](https://github.com/onegov/onegov-cloud/commit/68dd72486ccec8fa57adf9dd42036be7fb0bda62)

### Core

##### Replaces free-text analytics code with configurable providers

`Feature` | [OGC-2865](https://linear.app/onegovcloud/issue/OGC-2865) | [232119d51a](https://github.com/onegov/onegov-cloud/commit/232119d51a51b820c0603b4d35583e30b47825c5)

##### Makes default Content-Security-Policy more strict

Core: Makes default Content-Security-Policy more strict

This also updates foundation6 to the latest version as well as various
JS components, so they comply with the more strict CSP

`Feature` | [OGC-2740](https://linear.app/onegovcloud/issue/OGC-2740) | [231ad17b91](https://github.com/onegov/onegov-cloud/commit/231ad17b916e951909a0889f570f7b3eb1407aba)

##### Fix duplicate Message-ID header causing email queue failures.

`Bugfix` | [60ff3e03a5](https://github.com/onegov/onegov-cloud/commit/60ff3e03a5e2ae09e2a1823dc6d21f9a1dd01504)

##### Fix transfer command to use DSN connection parameters.

The transfer command was using `sudo -u postgres psql` which connects
to the system postgres user's default instance instead of respecting
the `onegov.yml` DSN configuration. This commit allows to use ports other 
than 5432 locally.

`Bugfix` | [6fc268cab6](https://github.com/onegov/onegov-cloud/commit/6fc268cab6d70a7c6269888acdc82f03bf69d4c8)

### Directory

##### Rename sidebar contact field

`Feature` | [OGC-2829](https://linear.app/onegovcloud/issue/OGC-2829) | [65fbf10196](https://github.com/onegov/onegov-cloud/commit/65fbf101961336bc24ee04e1546fc92e47851f75)

### Electionday

##### Adds map data and municipalities for 2026

`Feature` | [OGC-2906](https://linear.app/onegovcloud/issue/OGC-2906) | [6e8051b97d](https://github.com/onegov/onegov-cloud/commit/6e8051b97dc7a07636b0c126968bdc125de94208)

##### Fixes municipality and quarter data for 2026

`Bugfix` | [OGC-2906](https://linear.app/onegovcloud/issue/OGC-2906) | [57b7f49a21](https://github.com/onegov/onegov-cloud/commit/57b7f49a21c54e6aa46e505b46164d5b9c3eb2ff)

### Feriennet

##### Removes inline event handlers from templates

`Feature` | [OGC-2863](https://linear.app/onegovcloud/issue/OGC-2863) | [e357dd701e](https://github.com/onegov/onegov-cloud/commit/e357dd701e6d8c17285bdc0cabbfd61fb0fbb3a4)

##### Add narrow banners for email

`Bugfix` | [OGC-1460](https://linear.app/onegovcloud/issue/OGC-1460) | [170eea5533](https://github.com/onegov/onegov-cloud/commit/170eea5533674c7a238a58a872519df26c0ac12e)

##### Order of activities in activity widget

`Bugfix` | [PRO-1456](https://linear.app/projuventute/issue/PRO-1456) | [a854f104f1](https://github.com/onegov/onegov-cloud/commit/a854f104f1681c20fd148a74462b2d50ddadce84)

##### Filter "show more" bugfix

`Bugfix` | [PRO-1452](https://linear.app/projuventute/issue/PRO-1452) | [dc02194d72](https://github.com/onegov/onegov-cloud/commit/dc02194d72ba7962a451c6639f35de9d6803dc1b)

### Org

##### Improves e-mail threading for customer-facing ticket e-mails

We achieve this by setting (and remembering) the `Message-ID` and
setting the corresponding `In-Reply-To` and `References` headers.

`Feature` | [OGC-2869](https://linear.app/onegovcloud/issue/OGC-2869) | [6d761226e2](https://github.com/onegov/onegov-cloud/commit/6d761226e224ec32a71a493c7088f50fb28105a8)

##### Allows accepted reservations to be adjusted by managers

`Feature` | [OGC-2887](https://linear.app/onegovcloud/issue/OGC-2887) | [8ec0519afb](https://github.com/onegov/onegov-cloud/commit/8ec0519afbdcfd2fe9f6a7f457ba6398b1bf9454)

##### Adds administrative reservation blockers in the occupancy calendar

`Feature` | [OGC-2780](https://linear.app/onegovcloud/issue/OGC-2780) | [fbf6bf5cda](https://github.com/onegov/onegov-cloud/commit/fbf6bf5cdaeae102ce2817e39e37d6064d863ddb)

##### Fixes crash in invoice export for a large number of ticket groups

`Bugfix` | [OGC-2902](https://linear.app/onegovcloud/issue/OGC-2902) | [f928399ca0](https://github.com/onegov/onegov-cloud/commit/f928399ca0c9a0e717c02b751329cf6ba2ded498)

### Pas

##### Extend kub api call timeouts

As we found various sentry issues related to kub api timeouts

`Feature` | [NONE](#NONE) | [b8de6b01e5](https://github.com/onegov/onegov-cloud/commit/b8de6b01e5abf0aa0f5991f17a03a533e835058e)

##### Fixes N+1 query.

`Bugfix` | [c84cbe7755](https://github.com/onegov/onegov-cloud/commit/c84cbe775507cb4999547e5e69961c3f10be5df1)

### Resource

##### On resource deletion, handle archived tickets' date fields that may contain "[redacted]" instead of a datetime object.

`Feature` | [OGC-2793](https://linear.app/onegovcloud/issue/OGC-2793) | [409a5a323d](https://github.com/onegov/onegov-cloud/commit/409a5a323df27de407c5b986460a987530c50a40)

### Town6

##### Sidebar navigation closing

`Bugfix` | [OGC-2871](https://linear.app/onegovcloud/issue/OGC-2871) | [93d40ac5bd](https://github.com/onegov/onegov-cloud/commit/93d40ac5bd7d98654fe1c915d91bd465c8f29688)

##### Fixes some link elements crashing during rendering

`Bugfix` | [03fc0ce134](https://github.com/onegov/onegov-cloud/commit/03fc0ce13437d7756b61bc72c99045ffc20b6baf)

##### Fix image selection bug

`Bugfix` | [OGC-2901](https://linear.app/onegovcloud/issue/OGC-2901) | [86f2a7b2b6](https://github.com/onegov/onegov-cloud/commit/86f2a7b2b69a570dc7f5451fc9b6bde70daf4757)

### User

##### Adds explicit `last_login` column.

`Feature` | [OGC-2454](https://linear.app/onegovcloud/issue/OGC-2454) | [790bad6a9a](https://github.com/onegov/onegov-cloud/commit/790bad6a9ac0ceb3e8515021e92eb8b571f174a7)

## 2025.71

`2025-12-29` | [23c7322afb...cadf75d90c](https://github.com/OneGov/onegov-cloud/compare/23c7322afb^...cadf75d90c)

### Feriennet

##### Hide RSS Feed

`Feature` | [PRO-1458](https://linear.app/projuventute/issue/PRO-1458) | [8cbd225102](https://github.com/onegov/onegov-cloud/commit/8cbd225102b2207d1959b782cb99021f9399801a)

##### "Delete user" button

Deletion of a user in feriennet is now possible under the following conditions:
-    Has no attendees with bookings in the currently active period
-    Has no unpaid invoices in any period
-    Is not an organizer of any activities
-    Is not an admin

`Feature` | [PRO-987](https://linear.app/projuventute/issue/PRO-987) | [c4a775e09e](https://github.com/onegov/onegov-cloud/commit/c4a775e09e935f39e452ffc7bad4b70be72151ba)

##### Delete attendees

`Feature` | [PRO-1436](https://linear.app/projuventute/issue/PRO-1436) | [1fb8ee16a1](https://github.com/onegov/onegov-cloud/commit/1fb8ee16a18b3b3f2ec81cdf2a4135243226fe4c)

### Pas

##### Gets rid of inline event handler.

`Bugfix` | [OGC-2860](https://linear.app/onegovcloud/issue/OGC-2860) | [dde589d60e](https://github.com/onegov/onegov-cloud/commit/dde589d60eb6c1d7105886234b4f1789545127b9)

## 2025.70

`2025-12-19` | [7e83cff80c...2bf159789f](https://github.com/OneGov/onegov-cloud/compare/7e83cff80c^...2bf159789f)

### Form

##### Adds select all/deselect all buttons for multi checkbox fields

The buttons only get displayed if there are at least five options to
choose from. This also fixes a small bug with form resets when
there is a treeselect field present.

`Feature` | [OGC-2369](https://linear.app/onegovcloud/issue/OGC-2369) | [388a69d422](https://github.com/onegov/onegov-cloud/commit/388a69d422f66e76d9d3995bf5c0ba53d7c62560)

##### Identify wrongly indented identifier

But prevent wrongly indentation when loading a form

`Feature` | [OGC-2370](https://linear.app/onegovcloud/issue/OGC-2370) | [2cb04a6c3a](https://github.com/onegov/onegov-cloud/commit/2cb04a6c3a1e04ded187c1b576a506bd9824fbed)

### Org

##### Specify hint for notifications about ticket messages

`Feature` | [OGC-2672](https://linear.app/onegovcloud/issue/OGC-2672) | [7e83cff80c](https://github.com/onegov/onegov-cloud/commit/7e83cff80ce90a15888bd6eb2a0f05028be7be62)

##### Adds additional ways discounts in reservations can be calculated

Previously discounts always applied to the price per item/hour and
ignored any prices defined through extra fields. Now you can choose
to apply the discounts to just the extras, or everything at the end
as well.

`Feature` | [OGC-2263](https://linear.app/onegovcloud/issue/OGC-2263) | [4225ae51ba](https://github.com/onegov/onegov-cloud/commit/4225ae51baa8acd18930c3fb078c7fa11dd3f372)

##### Add o'clock in events time display.

`Feature` | [OGC-2763](https://linear.app/onegovcloud/issue/OGC-2763) | [4fd9547d95](https://github.com/onegov/onegov-cloud/commit/4fd9547d95085f281ce8abf0c4225d1c3902353a)

##### Improves search ranking for records that match with their title

`Feature` | [OGC-2789](https://linear.app/onegovcloud/issue/OGC-2789) | [98151c54a2](https://github.com/onegov/onegov-cloud/commit/98151c54a25327cbd9cdd6973d08051954b44477)

##### Produces smaller query strings for large ticket group filters

This improves compatibility with nginx proxies without having to resort
to very large buffer sizes.

`Bugfix` | [OGC-2824](https://linear.app/onegovcloud/issue/OGC-2824) | [93858c4997](https://github.com/onegov/onegov-cloud/commit/93858c499716ad86e5eaf8ce7bd5c33dd64b4f52)

### Pas

##### Disable YubiKey.

The two-factor authentication will be handled via a different
method; therefore, we do not want to use a YubiKey for this
namespace.

`Bugfix` | [0e6bb6554b](https://github.com/onegov/onegov-cloud/commit/0e6bb6554b7ced8701765630ab50c1c3223e2f6f)

### Ris

##### Fix N+1 Query for Parliamentarian view

`Performance` | [OGC-2876](https://linear.app/onegovcloud/issue/OGC-2876) | [af8e5530c0](https://github.com/onegov/onegov-cloud/commit/af8e5530c051365a1a1eefa152b92dbd601c635a)

### Search

##### Adds basic search result highlighting

This also moves string normalization from the client to the Postgres
server. This involves a little bit of additional setup on the server
but provides a better result highlighting experience.

`Feature` | [OGC-2881](https://linear.app/onegovcloud/issue/OGC-2881) | [e3b9d7d410](https://github.com/onegov/onegov-cloud/commit/e3b9d7d410f3dbd277e4c31b430adbb06df2a85c)

### Town6

##### Fix wrong event tag translation for Parties

`Bugfix` | [OGC-2890](https://linear.app/onegovcloud/issue/OGC-2890) | [d5b58c8026](https://github.com/onegov/onegov-cloud/commit/d5b58c8026fc8ec4e3dbbb659c27e8efabeaf8e9)

### Wil

##### Adds cli command to rename meeting files before July 2025

`Feature` | [OGC-2815](https://linear.app/onegovcloud/issue/OGC-2815) | [63e3cca045](https://github.com/onegov/onegov-cloud/commit/63e3cca0457180d30000ae758831faf6c691bcc4)

##### Event import failed due to missing location data

Some events recently do not provide location data which made the nightly import fail.

`Bugfix` | [OGC-2875](https://linear.app/onegovcloud/issue/OGC-2875) | [5506bfbb42](https://github.com/onegov/onegov-cloud/commit/5506bfbb42f53212db20977d198cd231758ca637)

### Winterthur

##### Gets rid of inline JavaScript in templates

`Feature` | [OGC-2859](https://linear.app/onegovcloud/issue/OGC-2859) | [e5df575d22](https://github.com/onegov/onegov-cloud/commit/e5df575d226662fe81a522c3f03e47284788de88)

## 2025.69

`2025-12-09` | [b39432183e...68810065f9](https://github.com/OneGov/onegov-cloud/compare/b39432183e^...68810065f9)

### Directory

##### Accordion mode now reflects the content fields hide labels from configuration

`Feature` | [OGC-2832](https://linear.app/onegovcloud/issue/OGC-2832) | [546a3bd918](https://github.com/onegov/onegov-cloud/commit/546a3bd9188472ab90d1a8088eb5ba11ac52ab3b)

### Feriennet

##### Remove privacy option in general settings and add in export

`Feature` | [OGC-1454](https://linear.app/onegovcloud/issue/OGC-1454) | [4246ff777d](https://github.com/onegov/onegov-cloud/commit/4246ff777d51667de2dac8f11243b136d1943390)

## 2025.68

`2025-12-05` | [5440ea7e83...979b8b8912](https://github.com/OneGov/onegov-cloud/compare/5440ea7e83^...979b8b8912)

### Core

##### Applies a more strict `Cache-Control` setting for logged in users

`Feature` | [OGC-2753](https://linear.app/onegovcloud/issue/OGC-2753) | [7e72534569](https://github.com/onegov/onegov-cloud/commit/7e72534569b7dfbbc2f3245cf3ffe1c9dab3d67b)

### Form

##### Improve error message for comment field indentation errors

`Feature` | [OGC-2311](https://linear.app/onegovcloud/issue/OGC-2311) | [36912ab924](https://github.com/onegov/onegov-cloud/commit/36912ab924f9bad4f3bc88bc39c8a602741e51fb)

### Landsgemeinde

##### Move print button

`Feature` | [OGC-2830](https://linear.app/onegovcloud/issue/OGC-2830) | [7a527a7780](https://github.com/onegov/onegov-cloud/commit/7a527a7780289f3887f582348ce3b37c4569aa18)

##### Removes inline javascript from templates

`Feature` | [OGC-2861](https://linear.app/onegovcloud/issue/OGC-2861) | [34b4446c7b](https://github.com/onegov/onegov-cloud/commit/34b4446c7b856e3c8874176263f64b8288c31ba7)

### Org

##### Allows extra fields to be displayed in occupancy view

Also slightly changes the order of values in the occupancy view so the
most important information is least likely to be visually cut off.

`Feature` | [OGC-2843](https://linear.app/onegovcloud/issue/OGC-2843) | [e8f1bfd8bf](https://github.com/onegov/onegov-cloud/commit/e8f1bfd8bf58a2eb10c71935a0b38d7605233789)

##### Makes reservation date filtering on payments/invoices more flexible

`Feature` | [OGC-2600](https://linear.app/onegovcloud/issue/OGC-2600) | [3e6cba29b6](https://github.com/onegov/onegov-cloud/commit/3e6cba29b64673c3c0b6d87d0ebf3776c9f0fc04)

##### Allows related tickets to be muted/unmuted from any related ticket

`Feature` | [OGC-2844](https://linear.app/onegovcloud/issue/OGC-2844) | [e2ea34a04b](https://github.com/onegov/onegov-cloud/commit/e2ea34a04b26f1c4f07dbbf862cc0ab1acb965ee)

##### Adds a tree select filter widget for payment/invoices

`Feature` | [OGC-2824](https://linear.app/onegovcloud/issue/OGC-2824) | [0ac1805858](https://github.com/onegov/onegov-cloud/commit/0ac1805858df97dcda18dcbf54c117cb36d3c357)

##### Allows allocations to define their own pricing

This serves use-cases like charging more for reservations on a weekend

`Feature` | [OGC-2768](https://linear.app/onegovcloud/issue/OGC-2768) | [1e50067e5d](https://github.com/onegov/onegov-cloud/commit/1e50067e5d3de845c84b4bd54ef4696d73930d27)

##### Removes inline javascript from the templates

This is preparation work for tightening up our Content-Security-Policy

`Feature` | [OGC-2864](https://linear.app/onegovcloud/issue/OGC-2864) | [ec68f8a057](https://github.com/onegov/onegov-cloud/commit/ec68f8a0570b0e143480bfb502b5f3e1be160574)

##### Video iFrame error

`Bugfix` | [OGC-2837](https://linear.app/onegovcloud/issue/OGC-2837) | [ae0da86876](https://github.com/onegov/onegov-cloud/commit/ae0da86876e95009f8369c9f9da2d3cad8ab71f5)

##### Fix bad redirect when rejecting reservation with comment

`Bugfix` | [OGC-2786](https://linear.app/onegovcloud/issue/OGC-2786) | [b54f36cf36](https://github.com/onegov/onegov-cloud/commit/b54f36cf360dffdcb2ba7ab23d89e3140460c285)

### Pas

##### Fixes by-effect of RIS refactoring on PAS.

Fixes commission edit form not having a save button.

`Bugfix` | [OGC-2847](https://linear.app/onegovcloud/issue/OGC-2847) | [9e98b030b6](https://github.com/onegov/onegov-cloud/commit/9e98b030b60ef9b73e39566b72a71302c80a186a)

##### Fixes dropdown syncing for commission presidents.

`Bugfix` | [OGC-2846](https://linear.app/onegovcloud/issue/OGC-2846) | [a42fd32358](https://github.com/onegov/onegov-cloud/commit/a42fd3235844b39968b570b84394b0faa9004274)

##### Fixes dropdown syncing for parliamentarians.

`Bugfix` | [OGC-2846](https://linear.app/onegovcloud/issue/OGC-2846) | [fc831a5829](https://github.com/onegov/onegov-cloud/commit/fc831a582977276ab99894fb9cbc59a13bae25c4)

### Ris

##### Multiple parliamentary groups can now be linked to a political business

`Feature` | [OGC-2816](https://linear.app/onegovcloud/issue/OGC-2816) | [fffb5c21b2](https://github.com/onegov/onegov-cloud/commit/fffb5c21b2c5a6324ca9e56b46c6a92603b46e4a)

##### Improve filename extraction, extension and file icon determination

`Bugfix` | [OGC-2813](https://linear.app/onegovcloud/issue/OGC-2813) | [eb0b0a9942](https://github.com/onegov/onegov-cloud/commit/eb0b0a9942992ccb8f7501360db3101ca90ed078)

### Town6

##### Adds a search field to the list of political businesses

`Feature` | [OGC-2836](https://linear.app/onegovcloud/issue/OGC-2836) | [5440ea7e83](https://github.com/onegov/onegov-cloud/commit/5440ea7e83618533c8380c394e55b98c0f85c980)

## 2025.67

`2025-11-27` | [98c33a124a...c4d2fbf0ed](https://github.com/OneGov/onegov-cloud/compare/98c33a124a^...c4d2fbf0ed)

### Feriennet

##### Make occasion location multi line

`Feature` | [OGC-1451](https://linear.app/onegovcloud/issue/OGC-1451) | [c1ca601070](https://github.com/onegov/onegov-cloud/commit/c1ca601070445ae1818150219988d8f331a72933)

##### Organizer text if username is not set

Resolves sentry issue https://seantis-gmbh.sentry.io/issues/7025105745/

`Bugfix` | [NONE](#NONE) | [98c33a124a](https://github.com/onegov/onegov-cloud/commit/98c33a124a0fede9464dc53de04a6324fd5a76e2)

### Org

##### Add option to add imagesets to resources

`Feature` | [OGC-2276](https://linear.app/onegovcloud/issue/OGC-2276) | [f858a0cd87](https://github.com/onegov/onegov-cloud/commit/f858a0cd87aa6694458b1433126f677febf17c0a)

##### Adds a content type filter to the search

`Feature` | [OGC-2834](https://linear.app/onegovcloud/issue/OGC-2834) | [9a52069202](https://github.com/onegov/onegov-cloud/commit/9a52069202b758b474e7c005b78d7c0a7578bc65)

##### Avoids crash in search for malicious queries

`Bugfix` | [ce796dcc24](https://github.com/onegov/onegov-cloud/commit/ce796dcc246fa317e17b9f352a8faf93d7e3dbcb)

##### Changes ticket link in occupancy view for all logged in members

`Bugfix` | [OGC-2781](https://linear.app/onegovcloud/issue/OGC-2781) | [3c83cc09e0](https://github.com/onegov/onegov-cloud/commit/3c83cc09e0e0f92e2d5bee3207f39e5fb4fb984f)

### Pas

##### Fixes a bug in plenary session attendance.

`Feature` | [OGC-2787](https://linear.app/onegovcloud/issue/OGC-2787) | [5ea0bf004c](https://github.com/onegov/onegov-cloud/commit/5ea0bf004cdf3af1f846f49f37709923b233eacd)

### Ris

##### Remove political business number from overview

`Feature` | [OGC-2818](https://linear.app/onegovcloud/issue/OGC-2818) | [fa559658b3](https://github.com/onegov/onegov-cloud/commit/fa559658b36a5dc0e9a2ea40bda83ecc33178f38)

### Search

##### Makes parliamentarians available in search results

Makes parliamentarians, commissions and parliamentary groups documents independent of its age

`Feature` | [OGC-2788](https://linear.app/onegovcloud/issue/OGC-2788) | [bef509a57d](https://github.com/onegov/onegov-cloud/commit/bef509a57d2d484fac4a21783cd01d4611c90584)

### Town6

##### Adds a search field to the tickets and tickets archive

`Feature` | [OGC-2460](https://linear.app/onegovcloud/issue/OGC-2460) | [5e0b58d6b8](https://github.com/onegov/onegov-cloud/commit/5e0b58d6b8dff7d1f0f84eb2b82259a38c5e2cef)

##### Display allocation rule title below actions

`Bugfix` | [OGC-2819](https://linear.app/onegovcloud/issue/OGC-2819) | [e64567c7cc](https://github.com/onegov/onegov-cloud/commit/e64567c7ccb31c561bd2c7e3c4e09b779ea12b9f)

### User

##### Avoids crash for some second factor authentication failures

`Bugfix` | [3f9a6e6d03](https://github.com/onegov/onegov-cloud/commit/3f9a6e6d035a14cf371f9e7e1bced913cc381018)

## 2025.66

`2025-11-21` | [c001eb871d...df97031e21](https://github.com/OneGov/onegov-cloud/compare/c001eb871d^...df97031e21)

### Feriennet

##### Banners

`Feature` | [PRO-1443](https://linear.app/projuventute/issue/PRO-1443) | [7a37fb75df](https://github.com/onegov/onegov-cloud/commit/7a37fb75dffcd7d2dade97583b942b7ffd6dec0d)

##### New Privacy Settings

Users can now decide themselves if their contact data is shown to other attendees of the same course.

`Feature` | [OGC-1415](https://linear.app/onegovcloud/issue/OGC-1415) | [eef7415188](https://github.com/onegov/onegov-cloud/commit/eef7415188972d4a4cd2db48b4e011fca4e18116)

##### Line break for occasion description

`Bugfix` | [PRO-1449](https://linear.app/projuventute/issue/PRO-1449) | [6b98614db6](https://github.com/onegov/onegov-cloud/commit/6b98614db64d05f52a27be967d2e86aea4084d6e)

### Org

##### Adds cli command to list resources

`Feature` | [OGC-2335](https://linear.app/onegovcloud/issue/OGC-2335) | [0a935fd78c](https://github.com/onegov/onegov-cloud/commit/0a935fd78c5a5dd9ce733daf82ef96d680f6e85b)

##### Reservation button

`Feature` | [OGC-2441](https://linear.app/onegovcloud/issue/OGC-2441) | [3ed6fa2867](https://github.com/onegov/onegov-cloud/commit/3ed6fa286762b50f4be78115192a0680425c59ad)

##### Change editbar_links for allocation settings

`Bugfix` | [OGC-2368](https://linear.app/onegovcloud/issue/OGC-2368) | [d3040df735](https://github.com/onegov/onegov-cloud/commit/d3040df7353081b8e97489f8c0283afe0c6721e2)

### Search

##### Index parliamentarians, commissions and parliamentary groups

`Feature` | [OGC-2788](https://linear.app/onegovcloud/issue/OGC-2788) | [352d6a93c2](https://github.com/onegov/onegov-cloud/commit/352d6a93c232c15ed6d6e80590b7466737fcda8f)

### Swissvotes

##### News labels

Some text changes

`Feature` | [SWI-64](https://linear.app/swissvotes/issue/SWI-64) | [411fedc985](https://github.com/onegov/onegov-cloud/commit/411fedc98549ff46cc9727127010f1ef27b14ba4)

### Town6

##### Unlink Resource from payment and invoice before deleting it

`Bugfix` | [OGC-2719](https://linear.app/onegovcloud/issue/OGC-2719) | [eeb3e22489](https://github.com/onegov/onegov-cloud/commit/eeb3e224891e292ac5805cea8e8b12a330b355d9)

##### Anchor distance

`Bugfix` | [OGC-2777](https://linear.app/onegovcloud/issue/OGC-2777) | [042ef0f258](https://github.com/onegov/onegov-cloud/commit/042ef0f2587811300bdb7389ea574c917ac5bb27)

## 2025.65

`2025-11-16` | [cb11e65b71...a53b5d5f13](https://github.com/OneGov/onegov-cloud/compare/cb11e65b71^...a53b5d5f13)

### Town

##### Fix file details not shown

`Bugfix` | [OGC-2784](https://linear.app/onegovcloud/issue/OGC-2784) | [1bf4dda93d](https://github.com/onegov/onegov-cloud/commit/1bf4dda93d8bb51a69b8b5dd3501a3332c6e2ad9)

### Town6

##### Fixes footer contact and opening hours label for feriennet

`Bugfix` | [OGC-2424](https://linear.app/onegovcloud/issue/OGC-2424) | [0acc673b40](https://github.com/onegov/onegov-cloud/commit/0acc673b40084bd897acd5b2d5d15657c5260d9a)

## 2025.64

`2025-11-13` | [12f9839782...af0f368d08](https://github.com/OneGov/onegov-cloud/compare/12f9839782^...af0f368d08)

### Assembly

##### Add print icons

`Feature` | [OGC-2711](https://linear.app/onegovcloud/issue/OGC-2711) | [e39e916367](https://github.com/onegov/onegov-cloud/commit/e39e91636775b844eee510ea495412e5dcb07b7b)

### Feriennet

##### Volunteer activities

Only show activities needing more volunteers

`Feature` | [OGC-1417](https://linear.app/onegovcloud/issue/OGC-1417) | [d65cc9be8b](https://github.com/onegov/onegov-cloud/commit/d65cc9be8bfc29ae557f7c1e0fccc59c8069746a)

### Landsgemeinde

##### Links in Sidebar for assembly items

`Feature` | [OGC-2714](https://linear.app/onegovcloud/issue/OGC-2714) | [ab1f6d31f6](https://github.com/onegov/onegov-cloud/commit/ab1f6d31f6cfa14139d553f0f6f2015e227f2ca9)

### Org

##### More specific error message

`Feature` | [OGC-2722](https://linear.app/onegovcloud/issue/OGC-2722) | [12f9839782](https://github.com/onegov/onegov-cloud/commit/12f98397820d5f5d81eb55b2865d2fd264178fbd)

##### Link ticket instead of reservation

`Bugfix` | [OGC-2779](https://linear.app/onegovcloud/issue/OGC-2779) | [90f21c0159](https://github.com/onegov/onegov-cloud/commit/90f21c015946526a5b833449c736cf1c7fa716c2)

### Pas

##### Prevents a bug in user synchronization with admins.

Admins can add themselves to commissions for testing purposes.
This would result in them having their account permissions
downgraded to parliamentarian or president, if we didn't add this.

`Bugfix` | [OGC-2783](https://linear.app/onegovcloud/issue/OGC-2783) | [8a97c24954](https://github.com/onegov/onegov-cloud/commit/8a97c24954e7acc4e66602e73c8d2ccb6d53c12f)

### Town6

##### Makes link label for contact information and opening hours configurable

The footer settings allow to configure the link labels

`Feature` | [OGC-2424](https://linear.app/onegovcloud/issue/OGC-2424) | [4f303b0cdc](https://github.com/onegov/onegov-cloud/commit/4f303b0cdcdd5111b7c16385936fae308d0c2d11)

## 2025.63

`2025-11-10` | [6a3efb41f9...bf9c16100d](https://github.com/OneGov/onegov-cloud/compare/6a3efb41f9^...bf9c16100d)

## 2025.62

`2025-11-07` | [d90bbc51b7...c296944343](https://github.com/OneGov/onegov-cloud/compare/d90bbc51b7^...c296944343)

### Core

##### Clears browser cache on user logout

This provides a small extra layer of protection, in case any sensitive
content accidentally ended up in the browser's cache.

`Feature` | [OGC-2745](https://linear.app/onegovcloud/issue/OGC-2745) | [93be9cbff0](https://github.com/onegov/onegov-cloud/commit/93be9cbff0a4f72cf0399a358fbb7b47982575a4)

### Feriennet

##### Display wishphase if it's not in the past

`Bugfix` | [OGC-1444](https://linear.app/onegovcloud/issue/OGC-1444) | [ff53601345](https://github.com/onegov/onegov-cloud/commit/ff536013458acfad310e10d511d935c3f98c97dc)

### Landsgemeinde

##### Additional Documents for assembly

`Feature` | [OGC-2699](https://linear.app/onegovcloud/issue/OGC-2699) | [0f94d3a43a](https://github.com/onegov/onegov-cloud/commit/0f94d3a43afb228ef5b41ed8cda5264e7fb6a734)

##### Assembly item creation Bugfix

`Bugfix` | [OGC-2696](https://linear.app/onegovcloud/issue/OGC-2696) | [8b5bfd1595](https://github.com/onegov/onegov-cloud/commit/8b5bfd15954a3d55511747be9cbcc678ea5d240d)

### Org

##### Lowers refresh interval for resource iCal to 30 minutes

`Feature` | [OGC-2548](https://linear.app/onegovcloud/issue/OGC-2548) | [d90bbc51b7](https://github.com/onegov/onegov-cloud/commit/d90bbc51b7be17b447275cfd9147a2fa379aa971)

##### Adds another ticket PDF option which includes related tickets

`Feature` | [OGC-2708](https://linear.app/onegovcloud/issue/OGC-2708) | [1609c54ef6](https://github.com/onegov/onegov-cloud/commit/1609c54ef6c684c3d3cbf277f372850d6453efdc)

##### Add subsubsubtitle and h5

`Feature` | [bdc5e9b5de](https://github.com/onegov/onegov-cloud/commit/bdc5e9b5de017f305b36bb80cab70e79a264e99a)

##### Newsletter just show lead

Add option to just show the lead text of the news items in the newsletters.

`Feature` | [OGC-2343](https://linear.app/onegovcloud/issue/OGC-2343) | [ffba57f239](https://github.com/onegov/onegov-cloud/commit/ffba57f2399fdd6ffe8cc9d54ae9d94597ea0679)

##### Content Sidepanel

Option to define how many levels are displayed in the TOC-Sidepanel.

`Feature` | [OGC-2715](https://linear.app/onegovcloud/issue/OGC-2715) | [698fb15f40](https://github.com/onegov/onegov-cloud/commit/698fb15f405b5e04003c93ab9d51e1a6e05b208b)

##### Rename dashboard to overview

`Feature` | [OGC-2728](https://linear.app/onegovcloud/issue/OGC-2728) | [348e70a641](https://github.com/onegov/onegov-cloud/commit/348e70a641b744a3f9090497c1a873d93baff6e3)

##### Attaches reservations summary PDF to reservation acceptance mail

`Feature` | [OGC-2765](https://linear.app/onegovcloud/issue/OGC-2765) | [5d75b5d66b](https://github.com/onegov/onegov-cloud/commit/5d75b5d66be40defac0e5632516600d30dea8b4a)

##### Fixes reservation dates not being linked for migrated invoices

`Bugfix` | [OGC-2767](https://linear.app/onegovcloud/issue/OGC-2767) | [0d9d4c8ee2](https://github.com/onegov/onegov-cloud/commit/0d9d4c8ee2b68fd074acafd2d6c3750b99c057fa)

### Pas

##### Adds cronjob to sync parliamentarians and `User` accounts.

`Feature` | [OGC-2725](https://linear.app/onegovcloud/issue/OGC-2725) | [38ef00156a](https://github.com/onegov/onegov-cloud/commit/38ef00156a2734a2f3b9559f08f4b40bc38469a5)

### Ris

##### Properly handle interest ties for new parliamentarians

`Feature` | [OGC-2766](https://linear.app/onegovcloud/issue/OGC-2766) | [f5b2b91246](https://github.com/onegov/onegov-cloud/commit/f5b2b912462299ac037fbe7a5926d717a8ec5b25)

##### Cleanup unused relationships

They got replaced with relationships to meeting items

`Feature` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [d2f1272a27](https://github.com/onegov/onegov-cloud/commit/d2f1272a27a23963b2724c12cda7b17ded5706c2)

### Town6

##### Adds unit tests for political businesses views

`Feature` | [OGC-2481](https://linear.app/onegovcloud/issue/OGC-2481) | [5471bbd824](https://github.com/onegov/onegov-cloud/commit/5471bbd8248f71f568ef0e769353e0543655ea4c)

##### Adds unit tests for parliamentarian views including parliamentary group and commission

`Feature` | [OGC-2381](https://linear.app/onegovcloud/issue/OGC-2381) | [fce241c9be](https://github.com/onegov/onegov-cloud/commit/fce241c9bef6d43496d20c6f176851f657366e73)

##### Prefer `reply_to` in template over general email.

`Feature` | [OGC-2671](https://linear.app/onegovcloud/issue/OGC-2671) | [4637af1a54](https://github.com/onegov/onegov-cloud/commit/4637af1a540e574e93597f1b0de4cb52def750bf)

### User

##### Adds validation against a list of commonly used passwords

`Feature` | [OGC-2737](https://linear.app/onegovcloud/issue/OGC-2737) | [a048ece0af](https://github.com/onegov/onegov-cloud/commit/a048ece0afad0cffeb90d246c6a33c9733361e75)

## 2025.61

`2025-11-03` | [93a5f5203e...c79c709d87](https://github.com/OneGov/onegov-cloud/compare/93a5f5203e^...c79c709d87)

### Feriennet

##### Update banners.

`Feature` | [PRO-1437](https://linear.app/projuventute/issue/PRO-1437) | [ec5e2ff043](https://github.com/onegov/onegov-cloud/commit/ec5e2ff043644e0577e03e764e3c3c5dec59c03e)

### File

##### Adds `X-Content-Type-Options: nosniff` header to uploaded files

`Feature` | [OGC-2750](https://linear.app/onegovcloud/issue/OGC-2750) | [44b9456cba](https://github.com/onegov/onegov-cloud/commit/44b9456cbac23dc726941fcaf1c13485f238acf7)

##### Switches to `Content-Disposition: attachment` for most uploads

There's only really a small list of content types we want to serve
inline, such as images, videos and PDF files, we continue to serve
them inline and serve everything else as attachments.

`Bugfix` | [OGC-2733](https://linear.app/onegovcloud/issue/OGC-2733) | [8eb56af3c1](https://github.com/onegov/onegov-cloud/commit/8eb56af3c1b2642a30a499dd04ecf27bae752960)

### Org

##### Adds a my reservations PDF to the ticket list for RSV tickets

`Feature` | [OGC-2756](https://linear.app/onegovcloud/issue/OGC-2756) | [5ac8e0bd32](https://github.com/onegov/onegov-cloud/commit/5ac8e0bd323f51be7e3a970472562d9ce2fb8a7e)

##### Invalidates related TANs after authentication

This also decreases the validity period of mTANs used as a second factor

`Bugfix` | [OGC-2749](https://linear.app/onegovcloud/issue/OGC-2749) | [bb3782adb9](https://github.com/onegov/onegov-cloud/commit/bb3782adb99a2af293213e2cc1ebc7e5a32e710c)

##### Fixes crash in `file-links` template macro

`Bugfix` | [54e794bac3](https://github.com/onegov/onegov-cloud/commit/54e794bac36555d9adc1ba36e971a814984f2b06)

##### Uses a more sensible column as the `fts_id` for `ExternalLink`

`Bugfix` | [e7210a3096](https://github.com/onegov/onegov-cloud/commit/e7210a309647df9fade4e4ea8269b27b7befb2af)

##### Fixes invisible partitions in reservation calendar

`Bugfix` | [OGC-2764](https://linear.app/onegovcloud/issue/OGC-2764) | [c07ac95a1d](https://github.com/onegov/onegov-cloud/commit/c07ac95a1ddfb6a2eaa1be97a79bcbdde362635f)

### Search

##### Integrates indexer into transaction workflow with a data manager

This also refactors some code that relied on the old indexer behavior

`Feature` | [OGC-2759](https://linear.app/onegovcloud/issue/OGC-2759) | [24b68fba31](https://github.com/onegov/onegov-cloud/commit/24b68fba316962aa50edfb6870599eaa48efa6e4)

### Town6

##### Fixes empty links still rendered due to `populate_obj`.

`Bugfix` | [OGC-2761](https://linear.app/onegovcloud/issue/OGC-2761) | [835976629e](https://github.com/onegov/onegov-cloud/commit/835976629e8bebedf5fb67493e164e1b6b306a1c)

### User

##### Raises minimum password length from 8 to 10

`Feature` | [OGC-2736](https://linear.app/onegovcloud/issue/OGC-2736) | [2948b7da2e](https://github.com/onegov/onegov-cloud/commit/2948b7da2eb63a367f541cd38dd075f83e6d535d)

## 2025.60

`2025-10-24` | [7136036d60...4b63568190](https://github.com/OneGov/onegov-cloud/compare/7136036d60^...4b63568190)

### Search

##### Only processes indexer queue on the main thread

`Bugfix` | [7136036d60](https://github.com/onegov/onegov-cloud/commit/7136036d60d622f20ab80d98d309bc81481d45e3)

## 2025.59

`2025-10-24` | [bcafc9a898...ca05b98a32](https://github.com/OneGov/onegov-cloud/compare/bcafc9a898^...ca05b98a32)

### Search

##### Avoids potentially leaking connections within the indexer

`Bugfix` | [bcafc9a898](https://github.com/onegov/onegov-cloud/commit/bcafc9a89878970d7a6f4c173081ee0702a763b2)

##### Also disposes the indexer engine at the end just to be sure.

`Bugfix` | [98bce20025](https://github.com/onegov/onegov-cloud/commit/98bce200258276f06ad7068d33c1c16fedb7648c)

## 2025.58

`2025-10-24` | [3a7d6284d7...bca98ed899](https://github.com/OneGov/onegov-cloud/compare/3a7d6284d7^...bca98ed899)

## 2025.57

`2025-10-24` | [a92f06950b...d1e1b4df2c](https://github.com/OneGov/onegov-cloud/compare/a92f06950b^...d1e1b4df2c)

### Core

##### Changes default for `email_validator.CHECK_DELIVERABILITY`

We both use this validator directly and indirectly through WTForms.
However WTForms uses its own defaults for `check_deliverability` which
is different from `email_validator.CHECK_DELIVERABILITY`. This change
harmonizes the two defaults and avoids unnecessary I/O overhead.

`Bugfix` | [OGC-2494](https://linear.app/onegovcloud/issue/OGC-2494) | [91f31d08fb](https://github.com/onegov/onegov-cloud/commit/91f31d08fb4e5aeadeb428b64883dc38cb49f238)

### Landsgemeinde

##### Fix InDesign Import

`Bugfix` | [OGC-2683](https://linear.app/onegovcloud/issue/OGC-2683) | [ff0f061aaf](https://github.com/onegov/onegov-cloud/commit/ff0f061aafd591e035c559881efe966e7b4a8bdf)

##### Improves search results and suggestions

`Bugfix` | [OGC-2695](https://linear.app/onegovcloud/issue/OGC-2695) | [6bb53b3ee3](https://github.com/onegov/onegov-cloud/commit/6bb53b3ee310aff30dea160f6bcfac09031925e6)

##### Add content-sidebar for assembly items

`Bugfix` | [OGC-2698](https://linear.app/onegovcloud/issue/OGC-2698) | [87a1e60828](https://github.com/onegov/onegov-cloud/commit/87a1e608282e5177daced0611764765b100e00fb)

### Org

##### Increases batch size for invoice and ticket paginations

`Feature` | [OGC-2687](https://linear.app/onegovcloud/issue/OGC-2687) | [89218d1ad8](https://github.com/onegov/onegov-cloud/commit/89218d1ad8f8a9cef626d87f20820aadad942fc7)

##### Allows multiple ticket categories for filtering invoices/payments

`Feature` | [OGC-2703](https://linear.app/onegovcloud/issue/OGC-2703) | [bcc780577b](https://github.com/onegov/onegov-cloud/commit/bcc780577be5e40062a8b87df41ae32ff28ff03b)

##### Only considers last reservation in date filter in payments/invoices

This allows a cleaner separation of invoicing periods, since every
invoice / payment will have one reference date, instead of a range which
could partially overlap and cause it to show up in multiple periods.

`Feature` | [OGC-2704](https://linear.app/onegovcloud/issue/OGC-2704) | [b68c68c85c](https://github.com/onegov/onegov-cloud/commit/b68c68c85c0afdd1ab37e8a756821f9bb78fc95a)

##### Change internal link to use a searchable dropdown in editor.

`Feature` | [OGC-2351](https://linear.app/onegovcloud/issue/OGC-2351) | [58ef8b671b](https://github.com/onegov/onegov-cloud/commit/58ef8b671ba1a9c9e8c531317aa4c79ee915b611)

##### Displays selected filters in ticket invoice pdf export

`Feature` | [OGC-2702](https://linear.app/onegovcloud/issue/OGC-2702) | [648f6d15ba](https://github.com/onegov/onegov-cloud/commit/648f6d15ba3496138a55fa03d7f74b3665bda885)

##### Adds a filter for invoices with positive net amounts

`Feature` | [OGC-2701](https://linear.app/onegovcloud/issue/OGC-2701) | [3ed6d5c5fb](https://github.com/onegov/onegov-cloud/commit/3ed6d5c5fb0eeea2a5331633729f81ed274cf9a2)

##### Removes some of the now redundant payment list functionality

This functionality should be better served by the invoice list

`Feature` | [OGC-2705](https://linear.app/onegovcloud/issue/OGC-2705) | [bc9461cc57](https://github.com/onegov/onegov-cloud/commit/bc9461cc57c7253beef5d2e5c2ea98708a6673da)

##### Shows related tickets that were created as part of the same order

`Feature` | [OGC-2691](https://linear.app/onegovcloud/issue/OGC-2691) | [29e9a1c295](https://github.com/onegov/onegov-cloud/commit/29e9a1c2958cf5fa1f9b93604771a77d989a118c)

##### Increases visible date range for resource iCal

`Feature` | [OGC-2710](https://linear.app/onegovcloud/issue/OGC-2710) | [bd4a7865ee](https://github.com/onegov/onegov-cloud/commit/bd4a7865ee589065f679500e7eb06ca0f264cba3)

##### Adds a PDF export to my reservations with customizable date range

`Feature` | [OGC-2157](https://linear.app/onegovcloud/issue/OGC-2157) | [1b8001843d](https://github.com/onegov/onegov-cloud/commit/1b8001843dc92cadcf6a928ac57f2cc5f4337cd4)

##### Option to hide submitter email

`Feature` | [OGC-2654](https://linear.app/onegovcloud/issue/OGC-2654) | [a490f6c9c5](https://github.com/onegov/onegov-cloud/commit/a490f6c9c515604ca73f533792909f51a1f259f7)

##### Avoids sending empty daily newsletters

`Bugfix` | [OGC-2706](https://linear.app/onegovcloud/issue/OGC-2706) | [72aa08883f](https://github.com/onegov/onegov-cloud/commit/72aa08883f4a695e252943486f4fedfb66f0564c)

### Pas

##### Adds option in cli to sync just one user account.

`Feature` | [d498e1f823](https://github.com/onegov/onegov-cloud/commit/d498e1f823228037957130b35ca846be7123dda9)

##### Fixes translation.

`Bugfix` | [aa378ebfc0](https://github.com/onegov/onegov-cloud/commit/aa378ebfc0278b721b2bcd9564a0258fdb84a9f7)

##### Fixes issue where parliamentarian choices were not limited.

`Bugfix` | [eeb492a63f](https://github.com/onegov/onegov-cloud/commit/eeb492a63fc68d773c77919d181638833292f2e9)

##### Log 404 errors as warnings instead of errors in Kub api.

In sync, test users legitimately hit 404 response, triggering
Sentry alerts — these shouldn't be treated as errors requiring
investigation.

`Bugfix` | [96db52c8f5](https://github.com/onegov/onegov-cloud/commit/96db52c8f5bd7546b247d47bca0553c7b0060b94)

##### Log API check failures as warnings instead of errors

When the KUB API is temporarily unavailable during cronjob imports,
the API accessibility check raises RuntimeError, triggering Sentry
alerts

Builds on 96db52c8 which handled 404 errors for individual records.

`Bugfix` | [9ee85b6542](https://github.com/onegov/onegov-cloud/commit/9ee85b6542379cda7239a56784586cae9001d327)

### Search

##### Removes ElasticSearch integration

`Feature` | [OGC-1017](https://linear.app/onegovcloud/issue/OGC-1017) | [1f53cc147d](https://github.com/onegov/onegov-cloud/commit/1f53cc147d8ac35408d1580c8c825241724559eb)

##### Makes upgrade task more robust

`Bugfix` | [20bf43aeb7](https://github.com/onegov/onegov-cloud/commit/20bf43aeb7b7bf96adb3636ceecdfce25d3d6313)

### Ticket

##### Be a bit more robust in upgrade task.

This is a classic upgrade task ordering problem where
the ORM model has been updated but the database schema
hasn't been migrated yet. Only happened locally:

`sqlalchemy.exc.ProgrammingError:
(psycopg2.errors.UndefinedColumn) column tickets.closed_on
does not exist`

`Other` | [f8955ffa68](https://github.com/onegov/onegov-cloud/commit/f8955ffa68901cb150624cf24bcac858292211f0)

### Town6

##### Automatically subscribe new parliamentarians to newsletters

`Feature` | [OGC-2621](https://linear.app/onegovcloud/issue/OGC-2621) | [f82516e3f9](https://github.com/onegov/onegov-cloud/commit/f82516e3f9adb484388ec2c33ccb240a949cd306)

##### Lead text for iFrames

`Feature` | [OGC-2367](https://linear.app/onegovcloud/issue/OGC-2367) | [2c32002bfc](https://github.com/onegov/onegov-cloud/commit/2c32002bfc009fc56b9407bbeef5cad00376bcc2)

##### Custom text above footer for Form mails

`Feature` | [OGC-2467](https://linear.app/onegovcloud/issue/OGC-2467) | [e6a9cc4f24](https://github.com/onegov/onegov-cloud/commit/e6a9cc4f245ab73db00703bc713b19d01929dc3c)

##### Reservation Quota

`Bugfix` | [OGC-2681](https://linear.app/onegovcloud/issue/OGC-2681) | [a92f06950b](https://github.com/onegov/onegov-cloud/commit/a92f06950bcb8d9e12ba93d993a3c8378508ec48)

##### Only show dropdown if there is any public resource

`Bugfix` | [OGC-2680](https://linear.app/onegovcloud/issue/OGC-2680) | [15d32ef710](https://github.com/onegov/onegov-cloud/commit/15d32ef71049fa67be063a43a6ad672611309574)

##### Avoids including non-public directory entries in API

`Bugfix` | [OGC-2723](https://linear.app/onegovcloud/issue/OGC-2723) | [a4e9e415c1](https://github.com/onegov/onegov-cloud/commit/a4e9e415c13f5ff9ec21732596d3889286f0ca6d)

## 2025.56

`2025-10-08` | [613f9d83db...461edfdff1](https://github.com/OneGov/onegov-cloud/compare/613f9d83db^...461edfdff1)

### Gazette

##### Deletes `onegov.gazette` and `onegov.notice`

Gazette has been decommissioned, so these packages are no longer needed

`Feature` | [OGC-2678](https://linear.app/onegovcloud/issue/OGC-2678) | [2bbc479c71](https://github.com/onegov/onegov-cloud/commit/2bbc479c71bddf08aaf4f71e7d835c7f1c3ae487)

### Landsgemeinde

##### Political Business Styling

`Feature` | [OGC-2471](https://linear.app/onegovcloud/issue/OGC-2471) | [8204b85ef2](https://github.com/onegov/onegov-cloud/commit/8204b85ef2def53ddfdf431b0376c1c9ec7f520a)

##### Assembly name

`Bugfix` | [OGC-2674](https://linear.app/onegovcloud/issue/OGC-2674) | [ed7ebd0174](https://github.com/onegov/onegov-cloud/commit/ed7ebd0174086870c83eb629e4a6991b0682a90e)

### Org

##### Automatically complete incomplete URLs for Events

`Feature` | [OGC-2622](https://linear.app/onegovcloud/issue/OGC-2622) | [869fc78799](https://github.com/onegov/onegov-cloud/commit/869fc787991fa72f0484445aa4215babc4b77d07)

### Pas

##### Minor fixes.

`Bugfix` | [d744470a3a](https://github.com/onegov/onegov-cloud/commit/d744470a3a30860ee9fde5b6ec6b74a4c6f15742)

##### Minor fixes and refactoring.

Fixes a bug where default argument `import_type` (fallback
value) would be incorrectly applied.

`Bugfix` | [2bb86fe8d4](https://github.com/onegov/onegov-cloud/commit/2bb86fe8d48cef343438ee8db3f56665e3b49c0d)

### Pay

##### Upgrades to Stripe v13.0.0

`Feature` | [OGC-2658](https://linear.app/onegovcloud/issue/OGC-2658) | [2f4594a845](https://github.com/onegov/onegov-cloud/commit/2f4594a845912a461ddeb474dbc2cd4a8df2403b)

### Pdf

##### Removes lxml version pin

`Feature` | [OGC-2363](https://linear.app/onegovcloud/issue/OGC-2363) | [bb0d23ad7f](https://github.com/onegov/onegov-cloud/commit/bb0d23ad7fa62968b3f4f4dd5490829ec23e7a28)

### Search

##### Improves relevancy of search results in Postgres search

`Feature` | [OGC-1161](https://linear.app/onegovcloud/issue/OGC-1161) | [24c88cc69b](https://github.com/onegov/onegov-cloud/commit/24c88cc69bb51d0452259ec5e723fc847f18474a)

##### Fixes broken tests due to improper SQLAlchemy metadata isolation

`Bugfix` | [6950a3f9b0](https://github.com/onegov/onegov-cloud/commit/6950a3f9b0c89ffe039c45f036f7b83199cfea5d)

##### Improves result loading of Postgres search results

`Performance` | [OGC-508](https://linear.app/onegovcloud/issue/OGC-508) | [613f9d83db](https://github.com/onegov/onegov-cloud/commit/613f9d83dbafe81d09a310807fe837bd0b20a720)

### Town6

##### Add edit note as a format option

`Feature` | [OGC-2274](https://linear.app/onegovcloud/issue/OGC-2274) | [d9276e56ef](https://github.com/onegov/onegov-cloud/commit/d9276e56ef5969e1d4cf38ec35f570424ed732c4)

##### Option for custom daily newsletter name

`Feature` | [OGC-2344](https://linear.app/onegovcloud/issue/OGC-2344) | [71e0027835](https://github.com/onegov/onegov-cloud/commit/71e0027835a8c133db5b9ea5aa15cb113d44b22f)

##### Integration for external Chat links

`Feature` | [OGC-2470](https://linear.app/onegovcloud/issue/OGC-2470) | [a460e8939d](https://github.com/onegov/onegov-cloud/commit/a460e8939d176ee44455b9f75f32da5aa41baf01)

##### Fix order of political businesses

`Bugfix` | [OGC-2657](https://linear.app/onegovcloud/issue/OGC-2657) | [9390dcac1e](https://github.com/onegov/onegov-cloud/commit/9390dcac1ebe3faef3848341fa5be229780ec1c6)

##### Fix Typo

`Bugfix` | [OGC-2673](https://linear.app/onegovcloud/issue/OGC-2673) | [2d7b6c670c](https://github.com/onegov/onegov-cloud/commit/2d7b6c670cef0defc146454352c3f958576d2f8c)

##### Fix not being able to make reservation

`Bugfix` | [OGC-2681](https://linear.app/onegovcloud/issue/OGC-2681) | [9068a7980c](https://github.com/onegov/onegov-cloud/commit/9068a7980cb53197495d5dd211313d98be2ac905)

## 2025.55

`2025-09-30` | [3a7211c7b1...0c1abb0734](https://github.com/OneGov/onegov-cloud/compare/3a7211c7b1^...0c1abb0734)

### Api

##### Add Directories to API endpoints

`Feature` | [OGC-2628](https://linear.app/onegovcloud/issue/OGC-2628) | [3acba4b816](https://github.com/onegov/onegov-cloud/commit/3acba4b81657ace78851185eeedc82eb2fe6833b)

### Landsgemeinde

##### Add assembly redirect

`Feature` | [735e0caaa3](https://github.com/onegov/onegov-cloud/commit/735e0caaa3a9c26112e71f6554547d4ac8c0868e)

### Town6

##### Tag translation

No automatic translation for custom tags

`Bugfix` | [OGC-2646](https://linear.app/onegovcloud/issue/OGC-2646) | [87b7579b78](https://github.com/onegov/onegov-cloud/commit/87b7579b78461abd9a18faea6a0d9d6451d869ff)

## 2025.54

`2025-09-30` | [71f05ef6f4...c64c9d7060](https://github.com/OneGov/onegov-cloud/compare/71f05ef6f4^...c64c9d7060)

## 2025.53

`2025-09-30` | [bfc3672deb...34dd4cdab5](https://github.com/OneGov/onegov-cloud/compare/bfc3672deb^...34dd4cdab5)

### Pas

##### Adds custom user management and minor fixes.

`Feature` | [8166891e79](https://github.com/onegov/onegov-cloud/commit/8166891e79beea53a496a6a91c860b385312a26b)

## 2025.52

`2025-09-26` | [9548576332...dbe3704f11](https://github.com/OneGov/onegov-cloud/compare/9548576332^...dbe3704f11)

### Landsgemeinde

##### Import assembly as zip file

`Feature` | [OGC-2272](https://linear.app/onegovcloud/issue/OGC-2272) | [26390a491f](https://github.com/onegov/onegov-cloud/commit/26390a491fff68634612e364a7f3cbc4e7400c5c)

### Org

##### Adds invoicing parties and cost objects to invoices

`Feature` | [OGC-2643](https://linear.app/onegovcloud/issue/OGC-2643) | [392e16754b](https://github.com/onegov/onegov-cloud/commit/392e16754be0c5010bf127e654a9485c1f02cc29)

##### Fixes crash when an expired transient reservation contains files

`Bugfix` | [OGC-2645](https://linear.app/onegovcloud/issue/OGC-2645) | [9548576332](https://github.com/onegov/onegov-cloud/commit/9548576332d26e560807b37d65585898676e4103)

##### Avoids crashes in `parse_fullcalendar_request` for invalid dates

Instead we raise `HTTPBadRequest` which returns a 400 response

`Bugfix` | [SEA-1855](https://linear.app/seantis/issue/SEA-1855) | [21487f788e](https://github.com/onegov/onegov-cloud/commit/21487f788eaa392ad83263cbdaba8a6eb23857bf)

### Pas

##### Improve log overview with client side filtering, simplify.

`Feature` | [5addd8e640](https://github.com/onegov/onegov-cloud/commit/5addd8e640b298ed0e17744cf236afcd1ca4daa7)

##### Add permission system and user accounts for parliamentarians.

This is similar to 4f8e72cda44115127614b6184b35af45f5f53e06.

`Feature` | [OGC-2573](https://linear.app/onegovcloud/issue/OGC-2573) | [da76354d61](https://github.com/onegov/onegov-cloud/commit/da76354d61e778c70d3be841ac793c4a3a34025d)

##### Create ability to close settlement run.

`Feature` | [OGC-2586](https://linear.app/onegovcloud/issue/OGC-2586) | [a688f56b33](https://github.com/onegov/onegov-cloud/commit/a688f56b335fe13374808749fcf684e93f3adc48)

##### Fixes `KeyError` in `/import_logs` download

`Bugfix` | [OGC-2652](https://linear.app/onegovcloud/issue/OGC-2652) | [030cbbea8a](https://github.com/onegov/onegov-cloud/commit/030cbbea8a3ec157007d801af584ec29bb6ced98)

##### Fixes a couple of minor issues.

`Bugfix` | [fee7408fcf](https://github.com/onegov/onegov-cloud/commit/fee7408fcf487e7579a8d20b401328e39d29b171)

## 2025.51

`2025-09-23` | [b9c65577c5...2315af674a](https://github.com/OneGov/onegov-cloud/compare/b9c65577c5^...2315af674a)

### Cronjob

##### Fix missing translation in daily newsletter

`Bugfix` | [OGC-2590](https://linear.app/onegovcloud/issue/OGC-2590) | [2c2f4b9485](https://github.com/onegov/onegov-cloud/commit/2c2f4b94855c90f180a9cf82d07fb58348162cd2)

### Landsgemeinde

##### Multiple Name Options

Add setting for different names for assemblies

`Feature` | [OGC-2265](https://linear.app/onegovcloud/issue/OGC-2265) | [c0be3d5bdc](https://github.com/onegov/onegov-cloud/commit/c0be3d5bdc2e3455aaf7981194999329ac4e6ebb)

### Org

##### Fixes resource iCal no longer filtering to the resource

`Bugfix` | [OGC-2640](https://linear.app/onegovcloud/issue/OGC-2640) | [35eee6e387](https://github.com/onegov/onegov-cloud/commit/35eee6e3875867844049d77913e52a8852d31514)

### Pas

##### Refactors the import and fixes some issues.

- Prepares the import to be easily usable in cronjob.
- Use strategy pattern for logging, we potentially want 
  to have better debugging ability and show some logging
  in a view, to see what was imported.
- Get address of parliamentarian by calling `/people/{id}`
  endpoint directly. This we need to do anyhow for `customFields`.

`Feature` | [OGC-2021](https://linear.app/onegovcloud/issue/OGC-2021) | [23bdba011d](https://github.com/onegov/onegov-cloud/commit/23bdba011d705fac16b0a1bc69806efb365916da)

##### Add cronjob for import plus manual trigger.

`Feature` | [OGC-2091](https://linear.app/onegovcloud/issue/OGC-2091) | [8056ea8204](https://github.com/onegov/onegov-cloud/commit/8056ea82046d36d1090ab7d23f41ea9877f928da)

##### Dynamic hostname replacement for pagination URLs.

Fix a pagination issue where Kub API returns URLs with
different hostnames than the one used for initial requests.
Now dynamically replaces hostname in 'next' URLs with
the correct bridge.

`Bugfix` | [OGC-2091](https://linear.app/onegovcloud/issue/OGC-2091) | [f04c0584bc](https://github.com/onegov/onegov-cloud/commit/f04c0584bcedf641f8fa63eb98ad6b610480a1e2)

##### Mark commission attendance complete for bulk as well.

`Bugfix` | [OGC-2585](https://linear.app/onegovcloud/issue/OGC-2585) | [a7047e1268](https://github.com/onegov/onegov-cloud/commit/a7047e1268f75fee6c5fc1177000883ff8f151f8)

##### Show JSON import source in overview

`Bugfix` | [a4b56c35c9](https://github.com/onegov/onegov-cloud/commit/a4b56c35c96e6b93599397746d5d252aaee5366c)

##### Speed up api calls and make some corrections.

- Warn for parliamentarians without external IDs
- Log warnings for parliamentarians that won't be synchronized

`Other` | [a96bc88bee](https://github.com/onegov/onegov-cloud/commit/a96bc88beeb09aa6edfa056a47f0044c37a74241)

### Pay

##### Adds cronjob to cancel stale Worldline Saferpay transactions

This only applies to new transactions initiated after this change.

`Bugfix` | [OGC-2609](https://linear.app/onegovcloud/issue/OGC-2609) | [b9c65577c5](https://github.com/onegov/onegov-cloud/commit/b9c65577c595499f30d17409a69bf8971211ea19)

### Resources

##### Adds general information to resource view and resource settings

`Feature` | [OGC-2632](https://linear.app/onegovcloud/issue/OGC-2632) | [3c99c6d901](https://github.com/onegov/onegov-cloud/commit/3c99c6d9017730e4aee1cfe7f07ff40fac378446)

### Town6

##### Style links

`Feature` | [OGC-2398](https://linear.app/onegovcloud/issue/OGC-2398) | [1bae607dda](https://github.com/onegov/onegov-cloud/commit/1bae607dda2f67fec5154e79afb77b8a54fe74ab)

##### Adds impressum link to footer

`Feature` | [OGC-2448](https://linear.app/onegovcloud/issue/OGC-2448) | [8354caed88](https://github.com/onegov/onegov-cloud/commit/8354caed887fff1db0511dda87f17ca862ca790c)

##### More-list styling

`Bugfix` | [d9677ce4a7](https://github.com/onegov/onegov-cloud/commit/d9677ce4a779140f09165d830a71aa078c722cd3)

## 2025.50

`2025-09-16` | [01fda37130...f31113771d](https://github.com/OneGov/onegov-cloud/compare/01fda37130^...f31113771d)

**Upgrade hints**
- onegov-org --select /onegov_town6/wil wil-event-tags-to-german-as-we-use-custom-event-tags
### Core

##### Fixes making ElasticSearch unavailable in all CLI commands

This adds a new context specific setting `skip_es_client` which allows
skipping initializing ElasticSearch for commands that don't need it.

`Bugfix` | [2b4c28235d](https://github.com/onegov/onegov-cloud/commit/2b4c28235da9c3ec60a69df5f652108bda08ad77)

### Org

##### Xlsxwriter to specify worksheet title on creation call, fixes mypy issues

`Feature` | [NONE](#NONE) | [3a63298f53](https://github.com/onegov/onegov-cloud/commit/3a63298f5327248a639e4855d3158a0696519257)

### Pas

##### Resolve PDF download failures from invalid filenames.

Chromium Content-Disposition header broke
on filenames with commas.

`Feature` | [OGC-2620](https://linear.app/onegovcloud/issue/OGC-2620) | [74b5f88ba3](https://github.com/onegov/onegov-cloud/commit/74b5f88ba3821f21e86316c1cf44bdbd8422c89b)

##### Bidirectional sync of attendance choices.

`Feature` | [OGC-2607](https://linear.app/onegovcloud/issue/OGC-2607) | [0724604c9d](https://github.com/onegov/onegov-cloud/commit/0724604c9dfb60903a53578537e9346de367292f)

##### Adds the remaining three exports.

`Feature` | [OGC-1878](https://linear.app/onegovcloud/issue/OGC-1878) | [2be81c42f0](https://github.com/onegov/onegov-cloud/commit/2be81c42f09073f945ae98c00cf834a7384d6f79)

##### Add CLI for data import via API.

`Feature` | [OGC-2091](https://linear.app/onegovcloud/issue/OGC-2091) | [ef0df66086](https://github.com/onegov/onegov-cloud/commit/ef0df660868228481e65ef323033b8dd2f8619e3)

##### Allow parliamentarians to mark attendance complete per commission.

We're not closing commissions themselves. We're allowing
parliamentarians mark their attendance submission
as closed for a specific commission within a settlement run.

`Feature` | [OGC-2585](https://linear.app/onegovcloud/issue/OGC-2585) | [b5a72f0193](https://github.com/onegov/onegov-cloud/commit/b5a72f0193ff3ee55682688d7d1de488610907cc)

##### Fixes president query.

`Bugfix` | [OGC-2512](https://linear.app/onegovcloud/issue/OGC-2512) | [64a2d5d9b3](https://github.com/onegov/onegov-cloud/commit/64a2d5d9b3a7c388fe04c736551068c358b7c8bb)

### People

##### Fix yaml representation in text field

`Bugfix` | [NONE](#NONE) | [e4fc70350e](https://github.com/onegov/onegov-cloud/commit/e4fc70350e64ac7348ce9bfcba7c7794be5b735a)

### Ris

##### Switch back to round parliamentarian image

`Feature` | [OGC-2635](https://linear.app/onegovcloud/issue/OGC-2635) | [512498b575](https://github.com/onegov/onegov-cloud/commit/512498b57572aa2a6b3f9cfc94d222501b60515e)

### Wil

##### Event import: Switch to event categories from minasa and prevent duplicates in tag list

`Feature` | [OGC-2635](https://linear.app/onegovcloud/issue/OGC-2635) | [94c567a63a](https://github.com/onegov/onegov-cloud/commit/94c567a63af31d4354979df65dcbdb1e2ae11f9b)

## 2025.49

`2025-09-12` | [5231bc06ae...6aa4133c66](https://github.com/OneGov/onegov-cloud/compare/5231bc06ae^...6aa4133c66)

### Cronjob

##### Adds an offset of 2 days prior deletion of occurrences and events

Also removes the usage of future_occurrences that lead to early event deletions

`Feature` | [OGC-2562](https://linear.app/onegovcloud/issue/OGC-2562) | [871408b800](https://github.com/onegov/onegov-cloud/commit/871408b800246657b2beb6ba5f71e5a0d6c39c16)

### Org

##### Allows extra fields to be included in the iCal event description

`Feature` | [OGC-2592](https://linear.app/onegovcloud/issue/OGC-2592) | [5231bc06ae](https://github.com/onegov/onegov-cloud/commit/5231bc06ae2e72a84e1f5955984cf6dee2aebf8c)

##### Allows specifying a custom reservation confirmation text

This text will be included in reservation confirmation and summary
e-mails as well as on the ticket status page, after the reservation(s)
have been confirmed.

`Feature` | [OGC-2589](https://linear.app/onegovcloud/issue/OGC-2589) | [ea461c5724](https://github.com/onegov/onegov-cloud/commit/ea461c5724de7fa85b087e9fe47f6314c8092b63)

##### Adds customer message notifications to resource recipients

`Feature` | [OGC-2497](https://linear.app/onegovcloud/issue/OGC-2497) | [c15be87c26](https://github.com/onegov/onegov-cloud/commit/c15be87c26a6258136fc136d16a976ef0ee59ba3)

##### Adds an optional lead time to resources for public reservations

`Feature` | [OGC-2610](https://linear.app/onegovcloud/issue/OGC-2610) | [bc459fc602](https://github.com/onegov/onegov-cloud/commit/bc459fc602f57fab9b6d17d82bcb13a5eb82f730)

##### Includes more information in reservation notifications

`Feature` | [OGC-2588](https://linear.app/onegovcloud/issue/OGC-2588) | [7f088a0cbd](https://github.com/onegov/onegov-cloud/commit/7f088a0cbdc1f31f1710083340792cb03ef5ea97)

##### Allows changes to access in allocation rules to always propagate

Previously, if the existing allocation had one or more reservations, it
could not be deleted, so there was no new allocation with the new access
level for that date.

Now we allow existing future allocations to have their access modified.

`Feature` | [OGC-2629](https://linear.app/onegovcloud/issue/OGC-2629) | [ace3a5b84e](https://github.com/onegov/onegov-cloud/commit/ace3a5b84ecbefb3f907fd33208763202e2c6aab)

### Pas

##### Attendences edit and delete bulk edits.

`Feature` | [OGC-2594](https://linear.app/onegovcloud/issue/OGC-2594) | [81ec08f9a7](https://github.com/onegov/onegov-cloud/commit/81ec08f9a74986469e11bd7aa0f9f89c50dc4dab)

### Ris

##### Adds settings for predefined interest ties categories

`Feature` | [OGC-2507](https://linear.app/onegovcloud/issue/OGC-2507) | [1a384642b0](https://github.com/onegov/onegov-cloud/commit/1a384642b0b4b6736502abab38ac69053b8deb9d)

##### Remove unused type columns for RIS models

These models are only used in RIS not in PAS or elsewhere

`Feature` | [OGC-2445](https://linear.app/onegovcloud/issue/OGC-2445) | [8340cc5676](https://github.com/onegov/onegov-cloud/commit/8340cc5676d1314a0323e2a9e8e65941b7598149)

### Wil Event Import

##### Increase default event time to 2h

`Feature` | [OGC-2447](https://linear.app/onegovcloud/issue/OGC-2447) | [44533c7b5d](https://github.com/onegov/onegov-cloud/commit/44533c7b5d81297f71d3211bf08d36e9efa92a73)

## 2025.48

`2025-09-09` | [a9c8d96e8c...7cad8502c1](https://github.com/OneGov/onegov-cloud/compare/a9c8d96e8c^...7cad8502c1)

### Core

##### Ensures commands that create a new schema run `morepath.autoscan`

This way the SQLAlchemy table metadata is guaranteed to be complete
and matches what it looks like when we run the server.

`Bugfix` | [OGC-2583](https://linear.app/onegovcloud/issue/OGC-2583) | [91030ec372](https://github.com/onegov/onegov-cloud/commit/91030ec3725b6d4292b17b6eea75771374829afc)

### Landsgemeinde

##### Videoframes

Videoframes for videos in agenda-items

`Feature` | [OGC-2266](https://linear.app/onegovcloud/issue/OGC-2266) | [9c60344edf](https://github.com/onegov/onegov-cloud/commit/9c60344edf47900084edd4db964cee952cbaae51)

### Meeting

##### Adds unit tests for meeting views

`Feature` | [OGC-2381](https://linear.app/onegovcloud/issue/OGC-2381) | [c5d1dc0fbd](https://github.com/onegov/onegov-cloud/commit/c5d1dc0fbdee953ae2f2e6c10dce53bf00c402b3)

### Org

##### Adds a view for looking at all of the invoices

`Feature` | [OGC-2569](https://linear.app/onegovcloud/issue/OGC-2569) | [99d6e11c44](https://github.com/onegov/onegov-cloud/commit/99d6e11c44543f89baa11ca36850c6b4d1104ed3)

##### Adds a ticket category filter to invoices/payments

`Feature` | [OGC-2569](https://linear.app/onegovcloud/issue/OGC-2569) | [b801dfbd84](https://github.com/onegov/onegov-cloud/commit/b801dfbd849adc26d142e3bb087e4066e68dd47a)

##### Drops time portion from payment/invoice filter forms

`Feature` | [OGC-2598](https://linear.app/onegovcloud/issue/OGC-2598) | [b5dac86e24](https://github.com/onegov/onegov-cloud/commit/b5dac86e2459088abefcab9552a7a84ccedb705a)

##### Fix cronjob deletes unpublished events prior its end date

`Bugfix` | [OGC-2562](https://linear.app/onegovcloud/issue/OGC-2562) | [0e16554c3d](https://github.com/onegov/onegov-cloud/commit/0e16554c3db0377df29a2e9e4d6c3c9ccecef14c)

##### Makes the e-mail address for citizen login case-insensitive

Even though the local part can be treated case-sensitively by SMTP
servers, in reality no-one really does that. The host is also case-
insensitive. So treating the entire address as case-insensitive is
most pragmatic. Otherwise people will end up needing multiple logins
if their address has been spelled in multiple different ways.

`Bugfix` | [OGC-2601](https://linear.app/onegovcloud/issue/OGC-2601) | [d08bc704ad](https://github.com/onegov/onegov-cloud/commit/d08bc704ad50736f9948537eb867a696ef8ada50)

##### Fixes reservation errors sometimes not being displayed

For allocations that could be reserved with a single click, only the
first click would result in a visible error if it was not possible to
reserve the allocation.

`Bugfix` | [OGC-2578](https://linear.app/onegovcloud/issue/OGC-2578) | [352eb36dd7](https://github.com/onegov/onegov-cloud/commit/352eb36dd78d7402c9370de1d8cb240eca4ad591)

### Par

##### Fix inconsistencies in par and pas tables

`Bugfix` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [b391276802](https://github.com/onegov/onegov-cloud/commit/b391276802c06078b17f076a061cb1436cd0e4a6)

### Pas

##### Add attendences to settings.

`Feature` | [OGC-2605](https://linear.app/onegovcloud/issue/OGC-2605) | [1eda07e345](https://github.com/onegov/onegov-cloud/commit/1eda07e3453c54ebad00e674fe4473adf5b50587)

### Ris

##### Enable eager loading to reduce N + 1 query issues

`Feature` | [OGC-2595](https://linear.app/onegovcloud/issue/OGC-2595) | [a9c8d96e8c](https://github.com/onegov/onegov-cloud/commit/a9c8d96e8c1d9a99c54e76980f98a42cb353956f)

##### Remove all pas tables from db

`Feature` | [OGC-2604](https://linear.app/onegovcloud/issue/OGC-2604) | [1aaa9b7ea6](https://github.com/onegov/onegov-cloud/commit/1aaa9b7ea6e2b50251ec8e49648d98111f9a8a2e)

##### Create new meeting using form method

`Bugfix` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [46fa5e87ef](https://github.com/onegov/onegov-cloud/commit/46fa5e87efdcd3b8bd5ff23c6e54bbb2d463ce2d)

## 2025.47

`2025-09-04` | [acdb4252ef...e22d88493c](https://github.com/OneGov/onegov-cloud/compare/acdb4252ef^...e22d88493c)

### Org

##### Improves robustness of Kaba key revocation

Previously it was possible for a `KeyError` to be emitted, which would
have been caught by the views, since they do a `clients[site_id]`, even
though it definitely should not have been caught.

`Bugfix` | [OGC-2579](https://linear.app/onegovcloud/issue/OGC-2579) | [acdb4252ef](https://github.com/onegov/onegov-cloud/commit/acdb4252efccdbaab6351f2818a527a2fea5cffb)

### Pas

##### Adds default start date for commission.

`Feature` | [OGC-2591](https://linear.app/onegovcloud/issue/OGC-2591) | [20a477612e](https://github.com/onegov/onegov-cloud/commit/20a477612e4bb5b7f302e9479824c7e355036e1d)

### Town6

##### Table

Add scroll to tables wider than the content, remove margin from p in table

`Feature` | [OGC-2270](https://linear.app/onegovcloud/issue/OGC-2270) | [f5a9883bd0](https://github.com/onegov/onegov-cloud/commit/f5a9883bd0dc47a2e7ed0567e4070d9f64d01850)

##### Content-sidebar

Only show content sidebar if there are more than 2 subtitles

`Feature` | [1398ba2dd0](https://github.com/onegov/onegov-cloud/commit/1398ba2dd07d466d7b069392547befef62b342e0)

##### Agenda item files

File upload for additional files

`Feature` | [OGC-2269](https://linear.app/onegovcloud/issue/OGC-2269) | [850949b51c](https://github.com/onegov/onegov-cloud/commit/850949b51cd78b467d6eab82acc6431b25c631c5)

## 2025.46

`2025-09-02` | [c01adb76b6...57240da96f](https://github.com/OneGov/onegov-cloud/compare/c01adb76b6^...57240da96f)

**Upgrade hints**
- onegov-org --select /onegov_town6/wil ris-wil-meetings-fix-audio-links
### Pas

##### Bulk add commission attendances.

`Feature` | [OGC-2489](https://linear.app/onegovcloud/issue/OGC-2489) | [56a3fe9f49](https://github.com/onegov/onegov-cloud/commit/56a3fe9f49731e4a40f94aa2cd616a90793357de)

### Ris

##### Show audio and video links for meetings

`Feature` | [OGC-2522](https://linear.app/onegovcloud/issue/OGC-2522) | [c01adb76b6](https://github.com/onegov/onegov-cloud/commit/c01adb76b6336ff441bfa0621fd00ffb07ea671a)

##### Adds export view to meeting in order to download related meeting item documents

`Feature` | [OGC-2297](https://linear.app/onegovcloud/issue/OGC-2297) | [d2a37ed20f](https://github.com/onegov/onegov-cloud/commit/d2a37ed20f4732e4ec37f0a9a85b2f7c88ccab15)

### Town6

##### Fix more-list

`Feature` | [015b897a87](https://github.com/onegov/onegov-cloud/commit/015b897a87ca1986f20770c27c1b2ec153b34518)

##### List Corrections

`Feature` | [aaf293052b](https://github.com/onegov/onegov-cloud/commit/aaf293052bf8ea579dfc70970eb728d873af653c)

##### Anchor links

Add anchor links to headings in main content

`Feature` | [OGC-2267](https://linear.app/onegovcloud/issue/OGC-2267) | [e35d58b11f](https://github.com/onegov/onegov-cloud/commit/e35d58b11f2caff4ad33732dbd1e00cae98ae7de)

## 2025.45

`2025-09-01` | [313087dab3...6fc92791b8](https://github.com/OneGov/onegov-cloud/compare/313087dab3^...6fc92791b8)

**Upgrade hints**
- onegov-org --select /onegov_town6/wil ris-make-imported-files-general-file
### Pas

##### Remove Legislative, Add '/files' entry.

`Bugfix` | [OGC-2402](https://linear.app/onegovcloud/issue/OGC-2402) | [87ed8854c2](https://github.com/onegov/onegov-cloud/commit/87ed8854c2a0f2517a4935b915b8b79bff59b613)

### Ris

##### Make imported files from type general

`Feature` | [OGC-2550](https://linear.app/onegovcloud/issue/OGC-2550) | [313087dab3](https://github.com/onegov/onegov-cloud/commit/313087dab35246dcd0578997076d8ab47a11a294)

##### Don't show access field for meeting and political business

All RIS information is public

`Feature` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [d2b375cc04](https://github.com/onegov/onegov-cloud/commit/d2b375cc0400f10effc8f3c2ae861bd89b44de0d)

##### Enhance layout for all views

`Feature` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [b87bae8692](https://github.com/onegov/onegov-cloud/commit/b87bae86928666803a3fea2ff2f6da1d92dc05af)

### User

##### Fixes crash in `User.get_initials` related to dots in the username

`Bugfix` | [4163ae4783](https://github.com/onegov/onegov-cloud/commit/4163ae47838f5a252b333b89e59e00cad197d971)

## 2025.44

`2025-08-28` | [225a83e987...00c68baacd](https://github.com/OneGov/onegov-cloud/compare/225a83e987^...00c68baacd)

### Org

##### Displays invoice items in ticket PDF

`Feature` | [OGC-2563](https://linear.app/onegovcloud/issue/OGC-2563) | [857cd3e652](https://github.com/onegov/onegov-cloud/commit/857cd3e6529ac342dfc8a1caeb86502a7aff7979)

##### De-emphasizes allocations that are past the resource deadline (#2014)

Previously these could appear green and only yielded an error once you
tried to actually reserve them. Now they should appear gray. One can
still attempt to reserve those allocations, just like with past
allocations, but it should be less frustrating over all.

`Feature` | [OGC-2334](https://linear.app/onegovcloud/issue/OGC-2334) | [6d477c0577](https://github.com/onegov/onegov-cloud/commit/6d477c057769a2d58bb14b00e29ff154af24385f)

##### Adds view to add a new reservation to an existing ticket

`Feature` | [OGC-2571](https://linear.app/onegovcloud/issue/OGC-2571) | [cca0b68557](https://github.com/onegov/onegov-cloud/commit/cca0b68557b693c227488d664c4c09406aabb518)

##### Includes ticket url in iCal event description for compatibility

`Bugfix` | [OGC-2575](https://linear.app/onegovcloud/issue/OGC-2575) | [897c9f10c5](https://github.com/onegov/onegov-cloud/commit/897c9f10c5c75981caebfd9de7b98ed3ab7c0652)

##### Makes reservations acceptance view more robust

If for whatever reason the ticket managed to transition into a state
where only some of the reservations have been accepted, it was then
impossible to accept the remaining reservations, since the validation
only checks the state on the first reservation and assumes all
reservations share that state.

`Bugfix` | [OGC-2576](https://linear.app/onegovcloud/issue/OGC-2576) | [af4496b612](https://github.com/onegov/onegov-cloud/commit/af4496b61206e6bfa460a1bf48b4c66548be7c27)

### Pas

##### Fixes `InvalidRequestError`.

`Bugfix` | [353074d970](https://github.com/onegov/onegov-cloud/commit/353074d970e757841105ced645e7b52f7ad07eeb)

##### Fix N+1 query in /changes.

`Performance` | [OGC-2560](https://linear.app/onegovcloud/issue/OGC-2560) | [a905c060da](https://github.com/onegov/onegov-cloud/commit/a905c060da9be59b09035b7136e9d049a83e4166)

### Ris

##### Remove access extension as information is pubic

`Feature` | [OGC-2567](https://linear.app/onegovcloud/issue/OGC-2567) | [551476ef92](https://github.com/onegov/onegov-cloud/commit/551476ef92c724e360524559e4ea269951e34d4a)

### Town6

##### Align padding for menu group

`Feature` | [NONE](#NONE) | [56edafef0d](https://github.com/onegov/onegov-cloud/commit/56edafef0d647917dec5989f257ca69f7fc9522b)

## 2025.43

`2025-08-22` | [8642ecad1b...e0d7756edf](https://github.com/OneGov/onegov-cloud/compare/8642ecad1b^...e0d7756edf)

### Landsgemeinde

##### Add status "draft"

`Feature` | [OGC-2268](https://linear.app/onegovcloud/issue/OGC-2268) | [d418096d74](https://github.com/onegov/onegov-cloud/commit/d418096d749cfaf990cf8bbef03ef2615bbe972a)

### Org

##### Hides tickets that can't be processed from tickets list

Previously they were displayed, but couldn't be opened, because the
filter happened after the query, so completely hiding would've broken
pagination.

We now do our best to apply the filter as part of the query, so we get
a correct pagination, total number of results etc.

This also fixes a corner-case with non-exclusive ticket permissions on
a ticket group vs. exclusive ticket permissions on the handler code.

`Bugfix` | [OGC-2459](https://linear.app/onegovcloud/issue/OGC-2459) | [f83e80efbc](https://github.com/onegov/onegov-cloud/commit/f83e80efbcd92520acf68d7adbbb9af26095546d)

##### Fixes incomplete fix for corner case in ticket permissions

`Bugfix` | [cc6cb4a2aa](https://github.com/onegov/onegov-cloud/commit/cc6cb4a2aa1e244f05d00680f32c9e1761e00e32)

##### Avoids sending ticket notifications to users without permissions

Previously all new tickets lead to a unrestricted global broadcast, but
since ticket permissions can cause some users to only see a subset of
all the tickets, they should only receive broadcasts for those tickets.

`Bugfix` | [OGC-2554](https://linear.app/onegovcloud/issue/OGC-2554) | [18d3ba973e](https://github.com/onegov/onegov-cloud/commit/18d3ba973ea119fb86a7705440cace0e17127c51)

### Ris

##### Reorder menu actions to Edit, Delete, then Add

`Feature` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [5249a732c4](https://github.com/onegov/onegov-cloud/commit/5249a732c45be35c888d66452a4c0cdc19bd64aa)

##### Show related meetings for political business

`Feature` | [OGC-2521](https://linear.app/onegovcloud/issue/OGC-2521) | [42cad7089f](https://github.com/onegov/onegov-cloud/commit/42cad7089f08faf9bf51b7c46448c23978e9c947)

##### Move menu to the top

Like elsewhere in town6

`Feature` | [OGC-2558](https://linear.app/onegovcloud/issue/OGC-2558) | [0f0d39b2b7](https://github.com/onegov/onegov-cloud/commit/0f0d39b2b717deee0fa805ce880508f2adf7d1f2)

##### Filtering for multiple parliamentarian attributes

`Feature` | [OGC-2509](https://linear.app/onegovcloud/issue/OGC-2509) | [cf4a5b2885](https://github.com/onegov/onegov-cloud/commit/cf4a5b288563a98fc9897b56532435ebbaa2fe57)

##### Handle empty status for political businesses

Older imported political businesses may have no status assigned

`Bugfix` | [OGC-2549](https://linear.app/onegovcloud/issue/OGC-2549) | [ac64ed1e03](https://github.com/onegov/onegov-cloud/commit/ac64ed1e03805211a9cdbc2b9ecba8a1bb12395f)

##### Fixes parliamentary group does not get processed when editing political business

`Bugfix` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [6a72477a71](https://github.com/onegov/onegov-cloud/commit/6a72477a71d11c315f0e09cab26d1dd7e98bfe91)

##### Meeting: Show political business type in any case

`Bugfix` | [OGC-2245](https://linear.app/onegovcloud/issue/OGC-2245) | [38520a2863](https://github.com/onegov/onegov-cloud/commit/38520a2863647a0b51611b92715bdde6df7fde03)

##### Resolve issue when creating political business with files

As files cannot be handled in the collection add from get_useful_data moving to populate_obj approach

`Bugfix` | [OGC-2551](https://linear.app/onegovcloud/issue/OGC-2551) | [5b421e4b61](https://github.com/onegov/onegov-cloud/commit/5b421e4b611b8028f512e4683df5713a2db16de4)

##### Make meeting form more efficient

`Bugfix` | [OGC-2556](https://linear.app/onegovcloud/issue/OGC-2556) | [2ebf4885f8](https://github.com/onegov/onegov-cloud/commit/2ebf4885f86055b87e1f640dcab00f1e520a98a8)

