import { describe, expect, it } from 'vitest'

import {
  findNavItem,
  NAV_ITEMS,
  NAV_SECTIONS,
  visibleNavSections,
} from '@/config/navigation'

describe('navigation model', () => {
  it('defines exactly the fourteen application links in order', () => {
    expect(NAV_ITEMS.map((item) => item.label)).toEqual([
      'Dashboard',
      'Officers',
      'Courses',
      'Course Eligibility',
      'Gap Analysis',
      'Nominations & Approvals',
      'Assignments & Rosters',
      'Attendance',
      'Feedback',
      'Reports',
      'Notifications',
      'System Activity',
      'Administration',
      'Settings',
    ])
  })

  it('gates gap analysis on the eligibility read permission (PT-12.07)', () => {
    const gaps = NAV_ITEMS.find((item) => item.to === '/gap-analysis')
    expect(gaps?.permission).toBe('eligibility:read')

    const visible = visibleNavSections(['eligibility:read'])
    expect(visible.flatMap((section) => section.items.map((item) => item.to))).toEqual([
      '/course-eligibility',
      '/gap-analysis',
    ])
  })

  it('uses unique routes and permissions on every item', () => {
    const routes = NAV_ITEMS.map((item) => item.to)
    expect(new Set(routes).size).toBe(routes.length)
    for (const item of NAV_ITEMS) {
      expect(item.permission).toMatch(/^[a-z]+:[a-z]+$/)
      expect(item.description.length).toBeGreaterThan(10)
    }
  })

  it('places every item in a labelled section', () => {
    expect(NAV_SECTIONS).toHaveLength(4)
    const sectioned = NAV_SECTIONS.flatMap((section) => section.items)
    expect(sectioned).toHaveLength(NAV_ITEMS.length)
    expect(NAV_SECTIONS.every((section) => section.label.length > 0)).toBe(true)
  })

  it('resolves the active item from a pathname', () => {
    expect(findNavItem('/')?.label).toBe('Dashboard')
    expect(findNavItem('/nominations')?.label).toBe('Nominations & Approvals')
    expect(findNavItem('/course-assignments/123')?.label).toBe(
      'Assignments & Rosters',
    )
    expect(findNavItem('/unknown')).toBeUndefined()
  })

  it('filters navigation to the permissions granted to the user', () => {
    const visible = visibleNavSections([
      'dashboard:view',
      'courses:read',
      'notifications:read',
    ])
    const labels = visible.flatMap((section) =>
      section.items.map((item) => item.label),
    )

    expect(labels).toEqual(['Dashboard', 'Courses', 'Notifications'])
    expect(
      visible.flatMap((section) => section.items.map((item) => item.label)),
    ).not.toContain('Administration')
  })

  it('gates system activity on the audit permission (PT-7.03)', () => {
    const activity = NAV_ITEMS.find((item) => item.to === '/system-activity')
    expect(activity?.permission).toBe('audit:read')

    const withoutAudit = visibleNavSections([
      'users:read',
      'settings:read',
      'reports:read',
    ])
    expect(
      withoutAudit.flatMap((section) => section.items.map((item) => item.to)),
    ).not.toContain('/system-activity')

    const withAudit = visibleNavSections(['audit:read'])
    expect(
      withAudit.flatMap((section) => section.items.map((item) => item.to)),
    ).toEqual(['/system-activity'])
  })
})
