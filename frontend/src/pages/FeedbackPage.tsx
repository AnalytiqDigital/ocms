import { useAuth } from '@/context/AuthContext'
import { FeedbackAssessmentsPage } from '@/pages/FeedbackAssessmentsPage'
import { OfficerFeedbackPage } from '@/pages/OfficerFeedbackPage'

export function FeedbackPage() {
  const { user } = useAuth()
  const isOfficerPortal =
    user?.roles.some((role) => role.code === 'officer') &&
    !user.permissions.includes('feedback:manage')

  return isOfficerPortal ? (
    <OfficerFeedbackPage />
  ) : (
    <FeedbackAssessmentsPage />
  )
}
