<!-- pagebreak -->

### 4.4.1 Account entry and registration

**Design intent.** The entry screen must explain the purpose of the product before requesting an account. The desktop layout places that explanation in the left panel and the form on the right. On smaller screens, the form appears in a single column. Sign in and sign up have links to one another, so a first time student does not need an administrator to provision an account.

![Figure 4.4a. Student account registration](../screens/desktop-light-01-signup.png)

Registration requests only an email address and password confirmation. The browser checks that the two passwords match and that the password is long enough. The server independently validates the request and assigns the student role. An existing email results in a friendly conflict message. This design satisfies FR1 without making administrator privileges selectable from the public form.

The sign in screen shares the typography and branding but asks only for the email and password. On success the role determines the destination. A student lands on the dashboard, and an administrator lands on Administration. The interface never shows a successful sign in until the server has established the session.

<!-- pagebreak -->

### 4.4.2 Dashboard and study navigation

**Design intent.** The proposed dashboard gives the student one meaningful next action in a prominent panel, followed by a summary of study activity. The navigation is consistent on student pages. Recent work should remain accessible without forcing a student to remember the name of a previous lesson.

![Figure 4.4b. Dashboard with review summary and recent work](../screens/desktop-light-15-dashboard-after.png)

The final dashboard shows the resume or study action, due review count, cards in review, mastered cards, and an average of recent quiz scores. The seven day chart uses the review schedule rather than generating a prediction. Recent study packs and attempts use separate lists because a generated pack and a completed attempt are different records.

The desktop sidebar keeps the dashboard, lesson library, study packs, practice and search in predictable locations. New lesson is available in the sidebar. A mobile navigation menu condenses these controls. There is no administrator navigation in the student layout.

<!-- pagebreak -->

### 4.4.3 Lesson creation and file handling

**Design intent.** Students need a lesson title and a place to combine materials. The initial layout places the title and study style at the top, a notes area below, and a visible file drop area. File selection should not immediately start an AI generation request.

![Figure 4.4c. Lesson creation with an imported file](../screens/desktop-light-04-lesson-new-files.png)

The final form accepts notes and selected PDF, DOCX and text materials. Extraction takes place in the browser. A ready file shows that its text was successfully read, whereas a scanned page may need recognition before saving. The form keeps every selected file visible so the student can decide what belongs in the lesson.

When the form is submitted, the API creates the lesson and the client saves its materials. The system then shows the lesson detail, with distinct study parts. This separates creating the lesson from generating a study pack and supports FR2 and FR3.

<!-- pagebreak -->

### 4.4.4 Lesson detail and study part generation

**Design intent.** A long reading should not be presented as a single opaque AI input. The intended page layout includes a list of source materials, then an independently actionable list of parts. Generation must communicate progress without blocking access to the rest of the lesson.

![Figure 4.4d. Assessment configuration and study pack progress](../screens/desktop-light-assessment-config.png)

The final page separates notes, materials and study parts. Each part carries its source label, so the student knows which portion of the reading will be used. The generation controls show whether a part is ready and permit generating individual parts or the remaining eligible parts.

The interface polls generation state after submission. A previously saved pack remains available even if a new generation fails. The Find headings action is confined to materials whose parts may still be reorganized safely. Its purpose is to mark existing headings, never to rewrite course text. This preserves the quotations on which FR4 and FR14 depend.

<!-- pagebreak -->

### 4.4.5 Material reader and source provenance

**Design intent.** The learner should be able to inspect the evidence behind a generated answer without leaving the application. The proposed reader appears over the lesson or study surface, with a searchable text view and labelled source pages or sections.

![Figure 4.4e. Material reader](../screens/desktop-light-07-reader.png)

The final reader uses the material's stored extracted text. A student can search for a phrase or navigate to the cited page or section. A cited quote is highlighted when opened from feedback. This is a source verification aid and does not assert that all interpretations given by a model are correct.

Imported open access sources use the same reader and carry their source attribution. The application stores only eligible text for import and shows an external link for results that cannot be stored. A student sees the source before choosing to use it, which avoids automatically mixing unrelated external material into the lesson.

<!-- pagebreak -->

### 4.4.6 Pack review and editing

**Design intent.** A study pack has a concept review and a practice activity. The intended review layout uses readable headings, structured study sections and an unambiguous action for beginning practice, instead of presenting a long chat transcript.

![Figure 4.4f. Study pack concept review](../screens/desktop-light-09-pack-review.png)

The client renders the saved pack as structured content. It can display the concept guide, study tables, questions and available map view. The pack editor permits corrections to wording and choices, with the cited excerpt available for checking. The server repeats the relevant validation on save rather than trusting client side edits.

Editing the pack changes future study activity. Previous attempts retain their question snapshots and scores. This separation of present content and historical evidence implements FR5 and avoids changing a learner's completed quiz when an answer is corrected later.

<!-- pagebreak -->

### 4.4.7 Practice interaction and evidence feedback

**Design intent.** A practice question needs a prompt, four clearly labelled choices, a progress indicator and a deliberate check answer action. Evidence should be available after the answer, when feedback can help the student understand the result.

![Figure 4.4g. Identification feedback adjacent to the cited passage](../screens/desktop-light-identification-feedback.png)

The final wide screen arrangement places choices on the left and feedback on the right. On a phone, these elements follow one another in reading order. The selected answer and correct choice are identified in text as well as by color. The answer key is not part of an unanswered quiz item response.

After submitting a choice, the student can open the source passage and the original reading. The report action allows a student to identify a faulty question. These controls support FR6 and FR11. Feedback is an opportunity to verify the material, not a replacement for reading it.

<!-- pagebreak -->

### 4.4.8 Results and targeted retry

**Design intent.** A results view should answer two questions: how the attempt went and what to study next. The principal score and retry action appear before the detailed answer review. A question strip provides a direct route to a particular item.

![Figure 4.4h. Results and missed question retry](../screens/desktop-light-12-results.png)

The final page displays the recorded score and per item grading. Students can jump to an item, inspect the explanation and return to the cited source. A retry can be created from the missed items, rather than requiring the learner to repeat correct answers from the same attempt.

The retry is a new attempt with a distinct score. The original attempt remains intact. If no item was missed, there is no eligible retry. The API is responsible for that eligibility decision, which satisfies FR7 independently of button visibility.

<!-- pagebreak -->

### 4.4.9 Review queue and examination setup

**Design intent.** Review and exams are related but different activities. A review queue presents questions when they are due, whereas examination setup selects a group of lessons, a question count and a time limit. The interface keeps the two actions separate to prevent confusion.

![Figure 4.4i. Review queue and examination setup](../screens/desktop-light-16-practice-hub.png)

The review panel reports due and scheduled cards and displays their upcoming distribution. Students may start a due review when eligible cards exist. The timing is calculated from persisted review records rather than from the browser clock alone.

The examination form lets the student establish the question pool and duration. It does not display answer explanations while an exam is in progress. The API checks the request and refuses configurations that cannot produce the requested number of questions. These workflows correspond to FR8 and FR9.

<!-- pagebreak -->

### 4.4.10 Timed examination and search

**Design intent.** The examination uses familiar question controls with a clearly visible timer. The interface must prevent the practice explanations from appearing before the examination is finished. Searching the library is a separate navigation activity that leads back to the owned source.

![Figure 4.4j. Timed examination in progress](../screens/desktop-light-17-exam.png)

The student saves answers during the examination and submits the attempt for grading. On expiration the server closes the attempt. The time limit is enforced by the server, even if a client is refreshed. This interaction prevents immediate correctness feedback from undermining the examination scenario.

The Search page indexes owned non archived lessons and their material sections. A result includes a snippet and a route to the location in the student's material. It is not a web search engine. The separate Find sources feature searches an external open access catalogue only on request.

<!-- pagebreak -->

### 4.4.11 Account administration

**Design intent.** Administration is a distinct role surface with tabs instead of student study navigation. Account management should expose identity and access state without exposing a student's uploaded notes. Administrative actions need explicit controls and visible results.

![Figure 4.4k. Administration account controls](../screens/desktop-light-19-admin-accounts.png)

The final Accounts view provides a searchable, paginated list, role and account status, and actions to create an account, change an eligible account's password or enable and disable access. Password values are not displayed in the list. A changed password invalidates current sessions for the affected account.

The API applies administrator role checks and prevents self disabling or password reset through these administrative endpoints. The interface's role restrictions improve navigation, but the server remains the security boundary for FR12.

<!-- pagebreak -->

### 4.4.12 Generation monitoring and reported questions

**Design intent.** The administrator needs to distinguish system failures from study content reports. The monitoring layout groups operational metrics in Overview, request diagnostics in Request logs, provider results in Generation activity and student reports in Reported issues.

![Figure 4.4l. Reported issue with the resolution action](../screens/desktop-light-21-admin-reported.png)

The final Reports view presents the report reason, status and enough context to locate the affected question. Administrators may mark an issue resolved or reopen it after review. The screenshot uses a synthetic test account and a report created during the screenshot tour. It is not evidence of a genuine student complaint.

The Generation activity tab records model, outcome, latency and failure reason, while the request log records route, status and duration. Neither tab displays raw prompt content, passwords or lesson text. This separation supports FR13 and gives the developer a practical way to investigate reliability without exposing private study materials.
