import { apiUrl } from '../../shared/api'

export const DEFAULT_ORGANIZATION_NAME = 'Календарь мероприятий'

export function organizationLogoUrl(organization) {
  return organization?.logo_version
    ? apiUrl(`/organization/logo?v=${encodeURIComponent(organization.logo_version)}`)
    : undefined
}
