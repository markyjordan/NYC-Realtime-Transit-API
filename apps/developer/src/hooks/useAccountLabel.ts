import { useUser } from '@clerk/react'
import { normalizeName } from './useNormalizedUserName'

type ClerkUser = ReturnType<typeof useUser>['user']

export function getAccountLabel(user: ClerkUser, fallback = 'Get Started') {
  if (!user) {
    return fallback
  }

  const firstName = normalizeName(user.firstName)

  return firstName || user.primaryEmailAddress?.emailAddress || fallback
}

export function useAccountLabel(fallback = 'Get Started') {
  const { user } = useUser()
  return getAccountLabel(user, fallback)
}
