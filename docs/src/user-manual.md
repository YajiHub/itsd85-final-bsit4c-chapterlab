<div class="titlepage">
<p>CENTRAL MINDANAO UNIVERSITY<br>College of Information Sciences and Computing<br>Department of Information Technology</p>
<p class="t">CHAPTERLAB</p>
<p>User Manual, Version 1.0</p>
<p style="margin-top:0.5in">Prepared by<br>______________________________<br>Developer</p>
<p style="margin-top:0.5in">FACULTY OF THE DEPARTMENT OF INFORMATION TECHNOLOGY<br>COLLEGE OF INFORMATION SCIENCES AND COMPUTING<br>CENTRAL MINDANAO UNIVERSITY</p>
<p style="margin-top:0.3in">IN PARTIAL FULFILLMENT OF THE REQUIREMENTS FOR THE SUBJECT<br>ITSD 85 SPECIAL TOPICS IN SOFTWARE DEVELOPMENT</p>
<p style="margin-top:0.3in">Submitted to Rinante M. Buntod, Subject Instructor<br>First Semester, Academic Year 2026 to 2027</p>
</div>

# Table of Contents

[[toc]]

# List of Figures

[[figures]]

<!-- body -->

# Chapter 1 Introduction

## 1.1 About ChapterLab

ChapterLab turns your own readings into practice. You add notes, PDF or Word files, or scanned pages to a lesson, and ChapterLab writes a study pack: a short concept guide and 5 to 20 questions in your chosen format. Every question shows a quotation from your reading that supports the answer, so you can check it. You then practise, retry what you missed, review on a schedule, take timed exams and search everything you have saved.

## 1.2 Who Should Use This Manual

| Role | What you can do |
|---|---|
| Student | Create lessons, generate and edit study packs, practise, review, take exams, use the Learning Hub (mastery, adaptive practice, flashcards, bookmarks, study planner), ask grounded Q&A, export packs, search and report a problem with a question |
| Administrator | Follow usage and service health on charts and the system health and backup tab, read request logs, enable or disable accounts, follow generation activity and read reported issues. Ordinary administrator views do not display private notes; protect downloaded backups |

## 1.3 Requirements

- A current version of Chrome, Edge, Firefox or Safari, on a computer or a phone.
- An internet connection.
- An email address for your account. Students create their own account on the sign up page; administrator accounts are set up by the course team.

# Chapter 2 Getting Started

## 2.1 Opening the System

1. Open the ChapterLab address given by your instructor in your browser.
2. The sign in page appears (Figure 2.1).

![Figure 2.1. Sign in page](../screens/desktop-light-01-signin.png)

## 2.2 Creating an Account

1. On the sign in page, select **Create an account**.
2. Type your **Email**, a **Password** of at least 8 characters, and the same password again in **Confirm password**.
3. Select **Create account**. ChapterLab signs you in and opens your dashboard.
4. If the email already has an account, the page says so. Select **Sign in** instead. New accounts are always student accounts.

![Figure 2.2. Create an account](../screens/desktop-light-01-signup.png)

## 2.3 Signing In

1. Type your **Email** and **Password**.
2. Select **Sign in**.
3. If the details are wrong, the page shows "Email or password is incorrect." Check them and try again. After 10 failed tries in five minutes you must wait a few minutes before trying again.

**Demonstration accounts.** For the demonstration copy only, the instructor receives sample accounts in the submission notes. These accounts hold sample lessons and no real student data. Never use your real password from another service in ChapterLab.

## 2.4 Finding Your Way Around

The sidebar on the left (a compact right-side slide-over drawer with scroll lock on phones) has **Dashboard**, **Lessons**, **Study packs**, **Practice**, **Learning hub**, **Search**, **Study break** and **Profile**. Administrators see **Administration** and **Profile**. The sun or moon button switches themes, and **Sign out** ends your session (sessions also end after 12 hours). On **Profile**, students can also permanently delete their own account after confirming their password.

The dashboard shows one next step in its dark panel: resume a practice or exam you left open, start the review questions due today, or study your newest pack. Below it are your latest study packs and recent practice.

The back link above a page title, such as **Lesson** or **Study packs**, returns you to the page you came from. If you opened the page directly, it returns to the list the page belongs to.

![Figure 2.3. Student dashboard](../screens/desktop-light-02-dashboard.png)

![Figure 2.4. Learning Hub mastery and adaptive practice](../screens/desktop-light-learning-mastery.png)

# Chapter 3 Using ChapterLab as a Student

## 3.1 Creating a Lesson

On phones, the materials upload card is shown before the notes field so files can be selected easily.

1. Open **Lessons** and select **New lesson**.
2. Enter a **Title**, for example "Week 3 Rendering".
3. Choose a **Study style**. It decides which study tables and question types your packs favour:
   - **Auto**: picks the tables from what the material contains. Use it when unsure.
   - **Theory**: definitions, distinctions and processes, with recall questions.
   - **Applied**: commands, procedures and troubleshooting, with scenario questions.
   - **Problem solving**: formulas and worked solutions, with calculation questions.
   - **Case-based**: cases and IRAC blueprints (Issue, Rule, Application, Conclusion), with scenario questions.
4. Optionally type or paste text into **Your notes (optional)**.
5. To add files, drag them onto **Drop readings, slides or handouts**, or select the area to choose files. PDF, DOCX and text files are accepted. You can add up to 40 files.
6. Wait until each file shows **Ready to save**. Scanned PDF pages without text are read with text recognition, which takes a little longer the first time.
7. Select **Create lesson** (the button shows how many files will be saved). The lesson page opens.

No files yet? A title is enough. Create the lesson, then use **Draft a study reading** or **Find sources** on the lesson page (section 3.10).

![Figure 3.1. New lesson form](../screens/desktop-light-03-lesson-new.png)

![Figure 3.2. Files read and ready to save](../screens/desktop-light-04-lesson-new-files.png)

## 3.2 The Lesson Page and Study Parts

Long readings are divided into **Study parts**, each a few pages or sections long (Figure 3.3). Each part can have its own study pack.

When at least two files in a lesson carry a number, the files and their parts follow that number, so Chapter 1 comes first whatever order you added them in. The number is read from the file name (Chapter, Module, Lesson, Unit, Week, Part, Topic, Lecture or Session followed by a number, or a name that starts with one, such as `02 - Normalization.pdf`), or else from a heading on the first pages; a contents page that lists several chapters does not count. Files without a number keep the order you added them and come after the numbered ones. The order cannot be changed by hand, so rename a file before adding it if its number is missing.

When ChapterLab reads a PDF, it looks for headings: the PDF's bookmarks, headings such as "Chapter 3", "Art. 1156", "Section 2" or "G.R. No.", and lines set in larger type. A part then ends at a heading where it can and is named after it, for example "casebook.pdf · pages 15-23 · Art. 1156. Obligations". Short sections are grouped into one part, and a section too long for one part continues in the next, marked "(continued)". A PDF without recognisable headings is divided at page edges. PDFs added before this feature keep their page-based parts; remove and add the file again to divide it by headings.

If a file has no headings that ChapterLab can see, for example a scanned PDF, a Word file without heading styles or a plain text file, select **Find headings** next to it under **Materials**. The AI agent reads the short lines of each page and points out which ones are section titles. Each line it names must appear on that page word for word, and the only change is that the line is marked as a heading: the text of your material is never rewritten. The study parts then follow those sections. If no headings are found, the parts stay divided by page. **Find headings** is not available for a file that already has headings or for one that study packs were already made from, because changing its parts would unlink those packs.

- **Read** opens a material in the reader. Use **Search in this material** to find a phrase (Figure 3.5).
- **Add more materials** adds files to an existing lesson; **Remove** deletes one material.
- **Edit title and notes** changes the lesson; **Delete** removes the lesson from your lists. Your practice history stays.

![Figure 3.3. Lesson page with study parts](../screens/desktop-light-05-lesson-page.png)

## 3.3 Generating a Study Pack

In the assessment upgrade, choose **Questions per pack** (5, 10, 15 or 20) and **Difficulty** before selecting a part or generating the remaining parts. Five questions and mixed difficulty remain the defaults. Larger requests may take longer; the AI must return the selected count with valid citations before the pack can be saved.

Choose one or several **Question formats**: multiple choice, true or false, identification, matching and sequencing. True or false questions show two options in that order. Identification prompts ask you to type a short answer. Matching pairs items; sequencing puts items in order. Selecting several formats produces a custom mixed pack. Each format provides the cited passage after grading.

1. On the lesson page, select **Generate first study pack**, or **Generate next part** for the following part.
2. To create packs for every part in turn, select **Generate all**. You can leave the page; generation continues, and the study progress card shows how many parts are ready (Figure 3.4).
3. When a pack is ready, the message **Study pack ready** appears.

If generation is unavailable (for example the free service limit is reached), ChapterLab says "Generation is unavailable. Try again later." Your saved packs still work. A student can generate up to five packs per hour.

![Figure 3.4. Assessment configuration and generated study pack](../screens/desktop-light-assessment-config.png)

![Figure 3.5. Reader with an imported material](../screens/desktop-light-07-reader.png)

## 3.4 Reviewing and Editing a Pack

For identification questions, the pack editor lets you edit accepted answers and add alternative terms (up to five). The existing question count stays fixed when editing a pack. Previous attempt snapshots retain their original answers.

1. Open **Study packs** and select a pack, or open it from the lesson page. Packs are grouped by lesson; choose a lesson under **Lesson**, or select **Only this lesson**, to see one lesson's packs.
2. Read the **Concept guide**, then the study tables below it. Each pack has two to six tables chosen for the material and the lesson's study style: **Key terms**, **Distinction**, **Process**, **Failure modes**, **Worked blueprint**, **Reference sheet** or **Cases**. Each table lists the paragraphs it draws on. On a phone, each table row is shown as a card. Packs made before study tables existed show **Compare concepts** instead.
3. Expand **Original source passages** to see the paragraphs the questions came from.
   Select **Map** to see the whole pack as a mind map: the pack title in the middle, the concept guide and each study table as branches. Open an item to read what the pack says about it.
4. To correct a question or a table, select **Edit pack**. Change the text and select **Save changes**. Each quotation must still appear in the cited paragraph; otherwise the field is marked and the pack is not saved.
   - In a table you can edit the heading and cells, use **Add row** (up to 12 rows), remove a row, or **Remove this table** while the pack has more than two.
   - **Question type** sets whether a question is Recall, Distinction, Scenario or Calculation.
5. **Archive pack** hides a pack you no longer need. Its practice history stays.

![Figure 3.6. Study pack review](../screens/desktop-light-09-pack-review.png)

![Figure 3.7. Pack editor](../screens/desktop-light-14-pack-editor.png)

## 3.5 Practising

1. Select **Start practice** on a pack.
2. The line above each question shows its number and type: **Recall**, **Distinction**, **Scenario** or **Calculation**. Choose one answer, which is then marked **Your pick**, and select **Check answer** (Figure 3.8). You can change your pick until you check it.
3. Read the feedback. For scenario and calculation questions, the note "The reading supports the rule; the answer is worked out from it." means the quoted passage states the rule, and the explanation shows how it applies to the question. Select **Open in the reading** to see the supporting sentence highlighted in your material (Figure 3.9).
4. Select **Next question** until the last one, then **View results**. The numbered circles above the question let you jump back to an earlier one, and missed questions turn red.
5. On the results page, select **Retry missed questions** to practise only the ones you got wrong (Figure 3.10).

![Figure 3.8. Practice question](../screens/desktop-light-10-question.png)

![Figure 3.9. Identification feedback with the source passage](../screens/desktop-light-identification-feedback.png)

![Figure 3.10. Results and retry](../screens/desktop-light-12-results.png)

## 3.6 Spaced Review

Every saved-pack question you miss goes into **Spaced review** and comes back after one day. Each time you answer it correctly when it is due, it waits longer (3, 7, 16 and then 35 days) until it is **Mastered**. A miss sends it back to the start. Fresh exam questions can be retried from their results but are not yet scheduled as review cards.

1. Open **Practice**. The review card shows how many questions are due and **See schedule** shows the coming days (Figure 3.11).
2. Select **Start review** and answer the due questions as in practice.

## 3.7 Taking an Exam

1. Open **Practice** and find **Exam mode**.
2. Choose **Saved question bank** to draw existing questions, or **Generate fresh mock exam** to request new questions from your lesson readings. In fresh mode, explicitly select one to five lessons with notes or materials, 5 to 20 questions, difficulty and question format. One generation allowance is used; the AI samples the selected readings rather than necessarily covering every page.
3. Select the **Time limit**, then **Start exam** or **Generate and start exam**. The timer shows **Time left** only after the attempt is created (Figure 3.12). If a fresh generation connection times out, check recent attempts before trying again.
4. Select **Save answer** for each question. Correct answers are not shown during the exam.
5. Select **Submit exam** when finished. When time runs out, the exam is submitted automatically and unanswered questions count as wrong.

Fresh exam questions show a lesson and reading label, verified quotation and saved source passage in the results. They do not create separate study packs. Use **Retry missed questions** to revisit them.

![Figure 3.11. Practice page with review and exam setup](../screens/desktop-light-16-practice-hub.png)

![Figure 3.12. Timed exam](../screens/desktop-light-17-exam.png)

## 3.8 Searching Your Materials

Search finds the exact words you type (capital letters do not matter) in your notes, uploaded files and imported sources, across all your lessons. It does not search study packs, quiz questions or the web.

1. Open **Search** and type a word or phrase in **Search your materials**.
2. Select a result to open the lesson at that page or section (Figure 3.13).

![Figure 3.13. Search results](../screens/desktop-light-18-search.png)

## 3.9 Reporting a Problem with a Question

1. After answering, select **Report a problem**.
2. Choose **Answer seems incorrect**, **Source does not support the answer** or **Question is unclear**.
3. Select **Send report**. Administrators see the report; you can still edit the pack yourself.

## 3.10 Drafting a Reading and Finding Sources Online

If you are studying a broad college subject (such as "Mathematics in the Modern World") and have no files yet, select **Draft a study reading** on the lesson page. Enter the topic and optional subtopics; the AI drafts a structured reading with examples and saves it as a lesson material that you can read and generate study packs from.

**Find sources** on the lesson page searches CORE for open access papers, theses and reports from university repositories (not Wikipedia or the open web). Use it to add outside reading to any lesson.

1. Open the lesson. On an empty lesson **Find sources** is already open; otherwise select **Show**.
2. Adjust the search words (only these words are sent to CORE; your notes stay private) and select **Search**.
3. Review each result's title, type, year, authors, repository and licence, then select **Add to lesson** on a result marked **Full text available**. It appears under **Materials** with an **Imported source** badge and credit line, and becomes study parts like any file.
4. Generate, practise and review it as usual; study packs display the authors, year, licence and an **Open original** link.

Results cannot be added when **No full text is available** or when **Its licence doesn't allow reuse** (ChapterLab stores only CC0, public domain, CC BY, CC BY-SA, CC BY-NC and CC BY-NC-SA works; others can still be viewed via **Open link**). Each student can run 30 searches per hour, and a source can be added once per lesson. Removing an imported source works like removing a file; existing packs keep working without the credit line.

## 3.11 Learning Hub and Interactive Materials

Open **Learning hub** for **Mastery** (per-lesson accuracy, weak question kinds and **Start adaptive practice** for due and missed items), **Flashcards** (tap-to-flip cards built from your study packs), **Bookmarks** (saved practice questions) and **Study planner** (target dates, daily question goals and one-tap **Practice today's goal**).

On a lesson page, **Ask about this material** answers questions strictly from your uploaded readings with verbatim verified citations. Study packs also support **Matching** and **Sequencing** question formats, checkboxes to track concept guide review progress, and PDF, Markdown or JSON downloads (with an option to include or omit answers).

## 3.12 Study Break and Focus Controls

Open **Study break** to play Block Clear, Word Guess or Word Forge. Use the shared atmosphere controls for optional lo-fi music, moving backgrounds and a configurable study and break timer. Start or pause the timer and adjust the volume as needed. These features are optional and do not affect assessment scores.

## 3.13 Managing Saved Work

Use the archived filter in **Lessons** or **Study packs** to **Restore** archived items or **Delete permanently** (completed attempt snapshots stay in your history). On **Practice**, browse paginated session history and delete an unwanted session only if you no longer need its results.

# Chapter 4 Using ChapterLab as an Administrator

## 4.1 Overview

Administration opens on the **Overview** tab (Figure 4.1). Choose **Last 7 days** or **Last 14 days** under **Period**; days follow your own time zone, and the page refreshes every minute.

- The tiles at the top count students, lessons, study packs, completed attempts and reported questions, and show the share of generations that succeeded with their median time.
- **Generations today** shows the runs started today (UTC) against the daily limit for the whole service, and the hourly limit for each student.
- **Laptop agent** shows whether the optional laptop agent is set up and answering: **Online**, **Busy** (handling up to three parallel requests), **Offline** or **Not set up**, with its models.
- **Study pack generations** shows succeeded and failed runs per day. Its note counts the runs that needed a fallback provider because the first one was busy or limited.
- **Student activity** shows attempts started, new accounts and imported sources per day.
- **API requests** shows the requests per day; **Errors and rate limits** shows server errors (5xx) and requests refused by a rate limit (429).
- **Successful packs by provider**, **Failed generations by cause** and **Generation time** summarise the generation service.
- **Slowest routes** lists the five slowest parts of the system by 95th percentile response time.

Point at or tab to a day in a chart to see its numbers. **Show as table** under each chart lists every value.

## 4.2 Request Logs

The **Request logs** tab lists recent requests to ChapterLab: the time, the route, the status, the response time and the signed in account (Figure 4.2). Choose a **Response type** (successful, client errors, rate limited or server errors) or search by route or email. ChapterLab keeps request logs for 14 days. They record the route pattern only, never lesson text, answers, passwords or the content of a request.

## 4.3 Managing Accounts

1. Sign in with an administrator account and open **Administration**.
2. The **Accounts** tab lists accounts with search and pages (Figure 4.3).
3. Select **Disable** to stop an account from signing in, or **Enable** to allow it again. You cannot disable your own account.
4. Select **New account** to open an account for someone who cannot use the sign up page. Enter the email, a temporary password of at least 8 characters and the role (Student or Administrator), then select **Create**. Give the person the password privately.
5. Select **Set password** on an account to give it a new password, for example when a student forgets theirs. Enter the new password and select **Save**. The account is signed out on every device. Change your own password from your own account, not here.

## 4.4 Generation Activity

The **Generation activity** tab lists each generation request with its time, provider, outcome and duration (Figure 4.4), and the study part it was for (**Part:**). A failed request lists every provider it tried with the result, and for invalid output a short check code, such as `quote_not_found:q3` (question 3 quoted text that is not in its passage). Use it to see whether the AI service is failing or limited. Lesson text and model output are never shown.

## 4.5 Reported Issues

The **Reported issues** tab lists questions that students reported, with the reason and the pack (Figure 4.5). Each report shows **Open** or **Resolved**. After checking the question, select **Mark resolved**; select **Reopen** to undo it.

## 4.6 System Health

The **System health** tab displays uptime, database latency, backup storage status, laptop agent reachability and 24-hour AI provider metrics. Administrators can create, browse (paginated), download, delete and **Restore** confidential backups, and configure the **Auto-backup schedule**. Restoring automatically creates a pre-restore safety backup, displays a restore summary card and preserves active sessions so you stay signed in. Never share downloaded backups publicly. Health metrics do not show lesson content.

![Figure 4.1. Administration: overview](../screens/desktop-light-22-admin-overview.png)

![Figure 4.2. Administration: request logs](../screens/desktop-light-23-admin-request.png)

![Figure 4.3. Administration: accounts](../screens/desktop-light-19-admin-accounts.png)

![Figure 4.4. Administration: generation activity](../screens/desktop-light-20-admin-generation.png)

![Figure 4.5. Administration: reported issues](../screens/desktop-light-21-admin-reported.png)

![Figure 4.6. Administration: system health and backups](../screens/desktop-light-admin-health.png)

# Chapter 5 Troubleshooting and FAQ

| Problem | What to do |
|---|---|
| "Email or password is incorrect." | Check the email and password. Ask the course team to check that your account is enabled. |
| "Too many sign-in attempts. Try again in a few minutes." | Wait five minutes and try again. |
| "Generation is unavailable. Try again later." | The AI service is busy or its free limit is reached. Try later; practise saved packs meanwhile. |
| "Limit of 5 generations per hour reached." | You can generate five packs per hour. Wait and try again. |
| "Could not read this file." | The file may be protected or damaged. Save it again as PDF or DOCX, or paste its text into notes. |
| A scanned page reads poorly | Scan at a higher resolution, or type the key passages into notes. |
| The exam closed before I finished | The time limit was reached. Answers saved before that are graded. |
| I signed out unexpectedly | Sessions end after 12 hours. Sign in again; your work is saved. |

**Can other students see my lessons?** No. Lessons, packs and results are visible only to you. Administrators see account details, generation activity, request logs and reports, not your notes.

**Is the AI always right?** No. Each answer is tied to a quotation from your reading, but always check the source and correct or report a wrong question.

**Can I study on my phone?** Yes. All pages work on phone screens (Figure 5.1).

![Figure 5.1. Practice on a phone](../screens/mobile-light-10-question.png)

# Chapter 6 Contact and Support

For account problems or errors not covered above, contact the development team through the course channel or the issue tracker of the project repository listed in the README. Include the page, the time, and the message shown. Do not send your password.
