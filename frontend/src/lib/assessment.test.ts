import { describe, expect, it } from 'vitest'

import {
  ATTENDANCE_STATUS_LABELS,
  COMPLETION_STATUS_LABELS,
  FEEDBACK_REQUEST_LABELS,
  FEEDBACK_STATUS_LABELS,
  GRADE_LABELS,
  buildAttendanceQuery,
  buildFeedbackQuery,
  buildGradeQuery,
  formatAnswerValue,
  formatGradeScore,
  gradeIsRecordable,
  isFeedbackLinkLive,
  normaliseRemarks,
} from '@/lib/assessment'
import type {
  AttendanceStatus,
  CompletionStatus,
  CourseGradeValue,
  FeedbackLink,
  FeedbackRequestStatus,
  FeedbackResponseStatus,
} from '@/types/assessment'

describe('assessment query serialisation', () => {
  it('trims search terms and omits blank filters', () => {
    expect(
      buildAttendanceQuery({
        course_id: 'course-1',
        q: '  Balogun ',
        page: 2,
      }),
    ).toBe('?course_id=course-1&q=Balogun&page=2')
    expect(buildAttendanceQuery({ q: '   ' })).toBe('')
    expect(buildAttendanceQuery({})).toBe('')
  })

  it('serialises attendance filters', () => {
    expect(
      buildAttendanceQuery({
        course_id: 'course-1',
        attendance_status: 'present',
        completion_status: 'completed',
        page_size: 20,
      }),
    ).toBe(
      '?course_id=course-1&attendance_status=present&completion_status=completed&page_size=20',
    )
  })

  it('serialises the feedback review queue filters', () => {
    expect(
      buildFeedbackQuery({
        status: 'under_review',
        course_id: 'course-9',
        q: ' Signals ',
        page: 1,
      }),
    ).toBe('?status=under_review&course_id=course-9&q=Signals&page=1')
  })

  it('serialises officer grade lookups for the 360 profile', () => {
    expect(
      buildGradeQuery({
        officer_id: 'officer-7',
        page_size: 100,
      }),
    ).toBe('?officer_id=officer-7&page_size=100')
    expect(buildGradeQuery({ grade: 'distinction' })).toBe('?grade=distinction')
  })
})

describe('assessment status presentation', () => {
  it('labels every workflow status', () => {
    const attendance: AttendanceStatus[] = [
      'pending',
      'present',
      'absent',
      'excused',
    ]
    const completion: CompletionStatus[] = [
      'in_progress',
      'completed',
      'incomplete',
      'withdrawn',
    ]
    const requests: FeedbackRequestStatus[] = [
      'pending',
      'submitted',
      'revoked',
    ]
    const responses: FeedbackResponseStatus[] = [
      'submitted',
      'under_review',
      'published',
    ]
    const grades: CourseGradeValue[] = [
      'distinction',
      'merit',
      'pass',
      'fail',
      'incomplete',
    ]

    for (const status of attendance) {
      expect(ATTENDANCE_STATUS_LABELS[status]).toBeTruthy()
    }
    for (const status of completion) {
      expect(COMPLETION_STATUS_LABELS[status]).toBeTruthy()
    }
    for (const status of requests) {
      expect(FEEDBACK_REQUEST_LABELS[status]).toBeTruthy()
    }
    for (const status of responses) {
      expect(FEEDBACK_STATUS_LABELS[status]).toBeTruthy()
    }
    for (const grade of grades) {
      expect(GRADE_LABELS[grade]).toBeTruthy()
    }
  })
})

describe('feedback link helpers (PT-6.02, PT-6.08)', () => {
  function link(patch: Partial<FeedbackLink>): FeedbackLink {
    return {
      request_id: 'request-1',
      status: 'pending',
      expires_at: '2026-11-19T10:00:00Z',
      used_at: null,
      url: 'https://ocms.local/feedback/submit/token-1',
      ...patch,
    }
  }

  it('treats only an open request with a URL as live', () => {
    expect(isFeedbackLinkLive(link({}))).toBe(true)
    expect(isFeedbackLinkLive(link({ url: null }))).toBe(false)
    expect(isFeedbackLinkLive(link({ status: 'submitted' }))).toBe(false)
    expect(isFeedbackLinkLive(link({ status: 'revoked' }))).toBe(false)
    expect(isFeedbackLinkLive(null)).toBe(false)
  })
})

describe('grade recording rules (PT-6.07)', () => {
  it('only allows grades once completion is recorded', () => {
    expect(gradeIsRecordable('completed')).toBe(true)
    expect(gradeIsRecordable('incomplete')).toBe(true)
    expect(gradeIsRecordable('in_progress')).toBe(false)
    expect(gradeIsRecordable('withdrawn')).toBe(false)
  })

  it('formats scores with a percentage or fallback text', () => {
    expect(formatGradeScore('92.50')).toBe('92.50%')
    expect(formatGradeScore('')).toBe('No score')
    expect(formatGradeScore(null)).toBe('No score')
  })
})

describe('answer presentation', () => {
  it('renders stored answers or a fallback', () => {
    expect(formatAnswerValue(4)).toBe('4')
    expect(formatAnswerValue('Good')).toBe('Good')
    expect(formatAnswerValue(null)).toBe('No response')
    expect(formatAnswerValue('')).toBe('No response')
  })

  it('normalises whitespace in administrative text', () => {
    expect(normaliseRemarks('  Strong   course\ncontent  ')).toBe(
      'Strong course content',
    )
  })
})
