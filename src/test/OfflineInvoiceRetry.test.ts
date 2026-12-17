import { AxiosError, type AxiosAdapter } from 'axios'
import { expect, it, vi } from 'vitest'
import { api, retryLastFailedApiRequest } from '@/lib/api'

it.each(['/zzp/customers', '/zzp/invoices', '/zzp/invoices/test-id/send'])(
  'checks connectivity without replaying a failed POST to %s',
  async url => {
    const original = api.defaults.adapter
    const requests: string[] = []
    const adapter: AxiosAdapter = async config => {
      requests.push(config.method + ' ' + config.url)
      if (config.method === 'post') throw new AxiosError('Network Error', 'ERR_NETWORK', config)
      return { data: {}, status: 200, statusText: 'OK', headers: {}, config }
    }
    api.defaults.adapter = adapter
    const log = vi.spyOn(console, 'error').mockImplementation(() => {})
    try {
      await expect(api.post(url, {})).rejects.toThrow()
      await expect(retryLastFailedApiRequest()).resolves.toBe(true)
      expect(requests).toEqual(['post ' + url, 'get /ops/health'])
    } finally {
      api.defaults.adapter = original
      log.mockRestore()
    }
  },
)
