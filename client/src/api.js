export const storage = {
  get: (key) => uni.getStorageSync(key) || '',
  set: (key, value) => uni.setStorageSync(key, value),
  remove: (key) => uni.removeStorageSync(key),
}

export function serverUrl() {
  return (storage.get('trafficServer') || import.meta.env.VITE_API_ORIGIN || '').replace(/\/$/, '')
}

function address(path) {
  const base = serverUrl()
  // #ifndef H5
  if (!base) throw new Error('请先设置后端地址，例如 http://192.168.1.8:8000')
  // #endif
  return base + path
}

function headers() {
  const token = storage.get('trafficToken')
  return token ? { Authorization: 'Bearer ' + token } : {}
}

const fieldLabels = { upload_ids: '证据附件', signature: '签名', occurred_at: '违章时间', fine: '罚款金额', plate_no: '车牌号' }

function errorText(body) {
  if (Array.isArray(body?.detail)) {
    return body.detail.map((item) => {
      const last = item.loc?.at(-1)
      const name = fieldLabels[last] || last || '输入'
      return name + '：' + (item.msg === 'Field required' ? '必填' : item.msg)
    }).join('；')
  }
  return body?.detail || '操作未完成，请稍后重试'
}

export async function api(path, method = 'GET', data) {
  const url = address(path)
  return new Promise((resolve, reject) => {
    uni.request({
      url, method, data, timeout: 15000, header: headers(),
      success: ({ statusCode, data: result }) => {
        if (statusCode >= 200 && statusCode < 300) resolve(result)
        else reject(new Error(errorText(result)))
      },
      fail: () => reject(new Error('无法连接后端，请检查服务地址和网络')),
    })
  })
}

export function query(values) {
  const pairs = Object.entries(values).filter(([, value]) => value !== '' && value != null)
  return pairs.length ? '?' + pairs.map(([key, value]) => encodeURIComponent(key) + '=' + encodeURIComponent(value)).join('&') : ''
}

export async function upload(path) {
  const url = address('/api/files')
  return new Promise((resolve, reject) => {
    uni.uploadFile({
      url, filePath: path, header: headers(), name: 'file',
      success: ({ statusCode, data }) => {
        let body
        try { body = JSON.parse(data) } catch { body = {} }
        if (statusCode < 300) resolve(body)
        else reject(new Error(errorText(body)))
      },
      fail: () => reject(new Error('文件上传失败，请检查网络')),
    })
  })
}

export async function openFile(path, fallbackName = '文档.pdf', mime = 'application/pdf') {
  const url = address(path)
  // #ifdef H5
  if (window.TrafficDemo && !mime.startsWith('image/') && !mime.startsWith('video/')) {
    const type = fallbackName.endsWith('.xlsx') ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' : mime
    window.TrafficDemo.saveFile(path, fallbackName, type, storage.get('trafficToken'))
    return
  }
  const response = await fetch(url, { headers: headers() })
  if (!response.ok) throw new Error(errorText(await response.json()))
  const href = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = href
  if (mime.startsWith('image/') || mime.startsWith('video/')) {
    anchor.target = '_blank'
    anchor.rel = 'noopener'
  } else {
    anchor.download = fallbackName
  }
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  setTimeout(() => URL.revokeObjectURL(href), 30000)
  // #endif
  // #ifndef H5
  return new Promise((resolve, reject) => {
    uni.downloadFile({
      url, header: headers(),
      success: ({ statusCode, tempFilePath }) => {
        if (statusCode !== 200) {
          reject(new Error('文件暂不可用或没有访问权限'))
          return
        }
        if (mime.startsWith('image/')) uni.previewImage({ urls: [tempFilePath] })
        else if (mime.startsWith('video/')) {
          // #ifdef APP-PLUS
          plus.runtime.openFile(tempFilePath)
          // #endif
          // #ifdef MP-WEIXIN
          uni.previewMedia({ sources: [{ url: tempFilePath, type: 'video' }] })
          // #endif
        } else uni.openDocument({ filePath: tempFilePath, fileType: fallbackName.split('.').pop(), showMenu: true })
        resolve()
      },
      fail: () => reject(new Error('文件下载失败')),
    })
  })
  // #endif
}
