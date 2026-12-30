import { readBase64 } from '../../shared/readBase64'

export async function saveFile(blob, filename, title = 'Отчёт по мероприятиям') {
  if (__MOBILE__) {
    // WebView не может надёжно скачать blob через ссылку. Передаём файл системному меню.
    const [{ Filesystem, Directory }, { Share }] = await Promise.all([
      import('@capacitor/filesystem'), import('@capacitor/share'),
    ])
    const data = await readBase64(blob)
    const file = await Filesystem.writeFile({ path: filename, directory: Directory.Cache, data })
    await Share.share({ title, files: [file.uri] })
    return
  }

  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.append(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

