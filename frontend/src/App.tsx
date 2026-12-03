import { Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth'
import { Layout } from './components/Layout'
import { RequireRole } from './components/RequireRole'
import { StudyAtmosphereProvider } from './lib/atmosphere'
import { TeacherAudioProvider } from './lib/teacherAudio'
import Admin from './pages/Admin'
import Dashboard from './pages/Dashboard'
import LearningHub from './pages/LearningHub'
import LessonDetail from './pages/LessonDetail'
import LessonForm from './pages/LessonForm'
import Lessons from './pages/Lessons'
import NotFound from './pages/NotFound'
import Packs from './pages/Packs'
import PackEditor from './pages/PackEditor'
import PracticeHub from './pages/PracticeHub'
import Profile from './pages/Profile'
import Workspace from './pages/Workspace'
import Results from './pages/Results'
import Search from './pages/Search'
import SignIn from './pages/SignIn'
import StudyBreak from './pages/StudyBreak'

export default function App() {
  return (
    <AuthProvider>
      <StudyAtmosphereProvider>
        <TeacherAudioProvider>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/signin" element={<SignIn key="signin" />} />
              <Route path="/signup" element={<SignIn key="signup" mode="signup" />} />
              <Route element={<RequireRole role="student" />}>
                <Route index element={<Dashboard />} />
                <Route path="lessons" element={<Lessons />} />
                <Route path="lessons/new" element={<LessonForm />} />
                <Route path="lessons/:lessonId" element={<LessonDetail />} />
                <Route path="lessons/:lessonId/edit" element={<LessonForm />} />
                <Route path="packs" element={<Packs />} />
                <Route path="packs/:packId" element={<Workspace />} />
                <Route path="packs/:packId/edit" element={<PackEditor />} />
                <Route path="practice" element={<PracticeHub />} />
                <Route path="practice/:attemptId" element={<Workspace />} />
                <Route path="learning" element={<LearningHub />} />
                <Route path="break" element={<StudyBreak />} />
                <Route path="search" element={<Search />} />
                <Route path="profile" element={<Profile />} />
                <Route path="attempts/:attemptId" element={<Results />} />
              </Route>
              <Route element={<RequireRole role="admin" />}>
                <Route path="admin" element={<Admin />} />
                <Route path="admin/profile" element={<Profile />} />
              </Route>
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </TeacherAudioProvider>
      </StudyAtmosphereProvider>
    </AuthProvider>
  )
}
