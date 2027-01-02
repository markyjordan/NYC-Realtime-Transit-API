import { useUser } from '@clerk/react'
import { useEffect, useRef } from 'react'

export function normalizeName(name: string | null | undefined): string | null {
  if (name == null) {
    return null
  }

  const trimmed = name.trim()

  if (!trimmed) {
    return null
  }

  return trimmed.charAt(0).toUpperCase() + trimmed.slice(1)
}

export function useNormalizedUserName() {
  const { isLoaded, user } = useUser()
  const lastAttemptRef = useRef<string | null>(null)

  useEffect(() => {
    if (!isLoaded || !user) {
      return
    }

    const firstName = normalizeName(user.firstName)
    const lastName = normalizeName(user.lastName)
    const firstNameChanged = firstName !== user.firstName
    const lastNameChanged = lastName !== user.lastName

    if (!firstNameChanged && !lastNameChanged) {
      return
    }

    const attemptKey = `${user.id}\u0000${user.firstName ?? ''}\u0000${user.lastName ?? ''}`

    if (lastAttemptRef.current === attemptKey) {
      return
    }

    lastAttemptRef.current = attemptKey

    void user
      .update({
        ...(firstNameChanged ? { firstName } : {}),
        ...(lastNameChanged ? { lastName } : {}),
      })
      .catch(() => {
        // Leave the stored name as-is if Clerk rejects the update; a later
        // user refresh will retry the normalization.
      })
  }, [isLoaded, user])
}
