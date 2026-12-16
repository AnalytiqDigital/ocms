import { BrowserRouter, Route, Routes } from 'react-router-dom'

import { RequireAuth } from '@/components/auth/RequireAuth'
import { RequirePermission } from '@/components/auth/RequirePermission'
import { FeedbackSounds } from '@/components/feedback/FeedbackSounds'
import { AppLayout } from '@/components/layout/AppLayout'
import { NAV_ITEMS } from '@/config/navigation'
import { AuthProvider } from '@/context/AuthContext'
import { AdministrationPage } from '@/pages/AdministrationPage'
import { AttendancePage } from '@/pages/AttendancePage'
import { CourseAssignmentsPage } from '@/pages/CourseAssignmentsPage'
import { CourseEligibilityPage } from '@/pages/CourseEligibilityPage'
import { CoursesPage } from '@/pages/CoursesPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { FeedbackAssessmentsPage } from '@/pages/FeedbackAssessmentsPage'
import { GapAnalysisPage } from '@/pages/GapAnalysisPage'
import { LoginPage } from '@/pages/LoginPage'
import { ModulePage } from '@/pages/ModulePage'
import { NominationsPage } from '@/pages/NominationsPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { OfficerProfilePage } from '@/pages/OfficerProfilePage'
import { OfficersPage } from '@/pages/OfficersPage'
import { PublicFeedbackPage } from '@/pages/PublicFeedbackPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { SystemActivityPage } from '@/pages/SystemActivityPage'

const moduleItems = NAV_ITEMS.filter(
  (item) =>
    item.to !== '/' &&
    item.to !== '/officers' &&
    item.to !== '/courses' &&
    item.to !== '/course-eligibility' &&
    item.to !== '/gap-analysis' &&
    item.to !== '/nominations' &&
    item.to !== '/course-assignments' &&
    item.to !== '/attendance' &&
    item.to !== '/feedback' &&
    item.to !== '/reports' &&
    item.to !== '/administration' &&
    item.to !== '/system-activity' &&
    item.to !== '/settings',
)

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <FeedbackSounds />
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/feedback/submit/:token" element={<PublicFeedbackPage />} />

          <Route element={<RequireAuth />}>
            <Route element={<AppLayout />}>
              <Route index element={<DashboardPage />} />

              <Route
                path="officers"
                element={
                  <RequirePermission permission="officers:read">
                    <OfficersPage />
                  </RequirePermission>
                }
              />
              <Route
                path="officers/:officerId"
                element={
                  <RequirePermission permission="officers:read">
                    <OfficerProfilePage />
                  </RequirePermission>
                }
              />

              <Route
                path="courses"
                element={
                  <RequirePermission permission="courses:read">
                    <CoursesPage />
                  </RequirePermission>
                }
              />
              <Route
                path="course-eligibility"
                element={
                  <RequirePermission permission="eligibility:read">
                    <CourseEligibilityPage />
                  </RequirePermission>
                }
              />
              <Route
                path="gap-analysis"
                element={
                  <RequirePermission permission="eligibility:read">
                    <GapAnalysisPage />
                  </RequirePermission>
                }
              />
              <Route
                path="nominations"
                element={                  <RequirePermission permission="nominations:read">
                    <NominationsPage />
                  </RequirePermission>
                }
              />
              <Route
                path="course-assignments"
                element={
                  <RequirePermission permission="assignments:read">
                    <CourseAssignmentsPage />
                  </RequirePermission>
                }
              />
              <Route
                path="attendance"
                element={
                  <RequirePermission permission="attendance:read">
                    <AttendancePage />
                  </RequirePermission>
                }
              />
              <Route
                path="feedback"
                element={
                  <RequirePermission permission="feedback:read">
                    <FeedbackAssessmentsPage />
                  </RequirePermission>
                }
              />
              <Route
                path="administration"
                element={
                  <RequirePermission permission="users:read">
                    <AdministrationPage />
                  </RequirePermission>
                }
              />
              <Route
                path="reports"
                element={
                  <RequirePermission permission="reports:read">
                    <ReportsPage />
                  </RequirePermission>
                }
              />
              <Route
                path="system-activity"
                element={
                  <RequirePermission permission="audit:read">
                    <SystemActivityPage />
                  </RequirePermission>
                }
              />
              <Route
                path="settings"
                element={
                  <RequirePermission permission="settings:read">
                    <SettingsPage />
                  </RequirePermission>
                }
              />

              {moduleItems.map((item) => (
                <Route
                  key={item.to}
                  path={item.to.slice(1)}
                  element={
                    <RequirePermission permission={item.permission}>
                      <ModulePage />
                    </RequirePermission>
                  }
                />
              ))}

              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
