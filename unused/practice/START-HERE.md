# Will Mira catch her bus?

Mira Sen checks the quality of parts at Tamarind Works, a manufacturing company with 10,000 employees. She takes the company bus to the factory each morning. If she misses it, her colleague on the night shift has to wait for her to take over.

The company uses **WorkElate** to share bus schedules. Employees can ask **Chief**, its AI assistant, where to board. Chief can check which route each employee takes.

## Monday morning

**8:40 am**  Mira checks her email. Her bus, **R017**, leaves from **Gate 4 at 9:10 am**. She heads there.

**8:52 am**  Two buses are due at Gate 4. The transport team moves R017 to **Gate 7**. The boarding staff confirm the change. Mira’s email still says Gate 4.

**9:00 am**  Mira is at Gate 4 with Robin Kaur, who takes **R070**. Someone calls out, “The bus has moved to Gate 7!” Neither knows which bus they mean.

Both employees ask Chief the same question.

> “I’m at Gate 4. Should I stay here or walk to Gate 7?”

- **Mira, R017** — Walk to Gate 7. Your bus leaves at 9:10 am.
- **Robin, R070** — Stay at Gate 4. Your bus leaves at 9:10 am.

## Who needs to move?

It takes four minutes to walk between the gates. If Mira leaves at 9:05 am, she’ll make it with a minute to spare. If Robin follows her, there’s no time to walk back.

**The challenge**

Help Chief send each employee one update for their own bus by 9:05 am. Give the route, confirmed gate and departure time. If the records disagree, say “We’re still checking your gate. Please ask the transport desk.”

At 9:00 am, WorkElate prepares a morning update for every active account. Some people also open the app at the same time. Try the same morning at both company sizes.

| Company size | Routes | Inactive accounts | Updates due by 9:05 |
| --- | ---: | ---: | ---: |
| 1,000 employees | 20 | 20 | 980 |
| 10,000 employees | 200 | 200 | 9,800 |

## Pick one part to solve

### 01 · Who should Dev contact?

Dev, the transport coordinator, needs Priya Rao to put up a sign. Two people on R017 share that name. How can he find the one who manages boarding?

### 02 · What should Chief remember?

At 8:54 Mira deletes a reminder to meet by the blue kiosk. At 8:58 she asks what the plan said at 8:43. Show Gate 4 for that earlier time. Leave out the deleted reminder.

### 03 · Can Dev print the new sign?

The approved schedule and the staff member at the gate must agree. Show Dev the two records that confirm Gate 7. If either is missing or they disagree, tell him to wait.

### 04 · Can everyone get the update in time?

Give people who open the app a full update by 9:02. Reach everyone else by 9:05. If a request fails, try again without sending the same person two messages.

*This fictional story uses the 10,000-person dataset. The 1,000-person version includes Mira’s route. Use the [practice guide](README.md) for the detailed rules and sample data.*
