# AcadAssist in action

[Download the walkthrough (MP4, 03:28, 1920 × 1080)](https://github.com/abh1ramkr/Agentic-AI-based-Academic-Assistant/raw/refs/heads/main/demo/acadassist.mp4) · [Video file](acadassist.mp4) · [Project overview](../README.md)

This silent recording follows a student and a faculty member through the same Machine Learning class. The browser runs the actual React interface against FastAPI with a temporary SQLite database and fictional accounts. The academic workflows run locally with Gemini disabled.

## Video chapters

| Start | Workflow | Screenshots |
| --- | --- | --- |
| 00:00 | **Student dashboard and academic progress**. Amal signs in, checks his subjects and attendance, then asks about marks without repeating the subject name. He sees how many classes he needs to reach 75%. | [Login](login.png) · [Student dashboard](student-dashboard.png) · [Recommendations](recommendations.png) |
| 00:29 | **Leave and certificate applications**. Amal provides his leave date and reason, reviews the application and submits it. He also requests a bonafide certificate. | [Leave request](leave-request.png) |
| 00:49 | **Faculty review and approval**. Rajesh opens the pending requests, checks each application and confirms the two decisions separately. | [Faculty dashboard](faculty-dashboard.png) · [Leave approval](leave-approval.png) · [Certificate review](certificate-review.png) |
| 01:19 | **Class performance and low attendance**. Rajesh checks his assigned subjects, students, exam results and low-attendance list. | [Class results](class-results.png) · [Low attendance](low-attendance.png) |
| 01:38 | **Mark attendance through chat**. Rajesh selects Machine Learning by number, enters **Today** and replies **All present except S2**. He checks the names and confirms the update. | [Attendance subject](attendance-subject.png) · [Attendance roster](attendance-roster.png) · [Attendance preview](attendance-preview.png) · [Attendance saved](attendance-saved.png) |
| 02:03 | **Create an assignment**. Rajesh selects the subject by name, adds a title, instructions and deadline, then reviews and publishes the assignment. | [Assignment](assignment.png) |
| 02:28 | **Post a class announcement**. Rajesh picks the subject by number, enters the lab reminder and event date, then confirms the post. | [Announcement](announcement.png) |
| 02:51 | **Student notifications and PDF download**. Amal returns to his chat, downloads his approved certificate and opens the notification bell. | [Certificate](certificate.png) · [Notifications](notifications.png) |
| 03:02 | **Check coursework and updated records**. Amal checks the assignment, announcement and approval status. His attendance has risen from 7/10 to 8/11. He marks the notifications as read. | [Course updates](course-updates.png) · [Student summary](student-summary.png) |

## Taking attendance in chat

![Faculty chat showing the selected class, date, names and attendance totals before confirmation](attendance-preview.png)

## From faculty post to student notification

| Assignment preview | Student notifications |
| --- | --- |
| ![Decision trees assignment with deadline and instructions](assignment.png) | ![The student notification panel after faculty updates](notifications.png) |

## Approved certificate

![Student chat with a button to download the approved certificate PDF](certificate.png)

For the isolated test setup and additional scenarios, see the [testing guide](../TESTING.md).
