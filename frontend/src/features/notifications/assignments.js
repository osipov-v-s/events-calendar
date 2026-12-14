import { request } from '../../shared/api'

export const listAssignments = (signal) => request('/notifications', { signal })

export async function markAssignmentsRead(eventIds) {
  if (eventIds.length) {
    await request('/notifications/read', { method: 'POST', body: { event_ids: eventIds } })
  }
}
