import type { User } from '@/types/auth'

export function getInitials(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean)
  const first = parts[0]?.charAt(0) ?? ''
  const last = parts.length > 1 ? (parts.at(-1)?.charAt(0) ?? '') : ''
  return `${first}${last}`.toUpperCase() || 'OC'
}

export function getDisplayName(user: User): string {
  return user.rank ? `${user.rank} ${user.full_name}` : user.full_name
}

export function getPrimaryRoleName(user: User): string {
  return user.roles[0]?.name ?? 'No role assigned'
}

export function getRoleSummary(user: User): string {
  return user.roles.map((role) => role.name).join(' · ')
}
