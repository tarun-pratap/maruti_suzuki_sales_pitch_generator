import { expect, test } from '@playwright/test'
import zxing from '@zxing/library'

const { BinaryBitmap, HybridBinarizer, QRCodeReader, RGBLuminanceSource } = zxing

// A07: every printed label decodes to a unique public URL that opens the intended unit.
test('eight printed QR labels decode to unique, working stock links', async ({ page, browser }) => {
  test.skip(test.info().project.name !== 'tablet-landscape', 'one viewport is enough')
  await page.goto('/qr')
  const labels = page.locator('.qr-label')
  await expect(labels).toHaveCount(8)
  const decoded: { ref: string; url: string }[] = []
  for (let i = 0; i < 8; i++) {
    const label = labels.nth(i)
    const ref = (await label.locator(':scope > div').nth(1).textContent())!.trim()
    const png = await label.locator('svg').screenshot()
    // Decode the rendered pixels (not the DOM text) with a real QR reader.
    const px = await page.evaluate(async (b64) => {
      const img = new Image()
      img.src = `data:image/png;base64,${b64}`
      await img.decode()
      const c = document.createElement('canvas')
      c.width = img.width; c.height = img.height
      const ctx = c.getContext('2d')!
      ctx.drawImage(img, 0, 0)
      const d = ctx.getImageData(0, 0, c.width, c.height).data
      const lum: number[] = []
      for (let j = 0; j < d.length; j += 4) lum.push((d[j] + d[j + 1] + d[j + 2]) / 3)
      return { w: c.width, h: c.height, lum }
    }, png.toString('base64'))
    const src = new RGBLuminanceSource(Uint8ClampedArray.from(px.lum), px.w, px.h)
    const text = new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(src))).getText()
    decoded.push({ ref, url: text })
  }
  expect(new Set(decoded.map((d) => d.url)).size).toBe(8)
  for (const d of decoded) {
    expect(d.url).toMatch(/\/c\/[A-Za-z0-9_-]{20,}$/)
    expect(d.url).not.toMatch(/VIN|TV-0/)
  }
  // Each code opens its own unit for an anonymous visitor (same machine; phone reachability is a manual check).
  const anon = await browser.newContext()
  const p = await anon.newPage()
  for (const d of decoded) {
    const r = await p.request.get(`/api/v1/public/cars/${d.url.split('/c/')[1]}`)
    expect(r.status()).toBe(200)
    expect((await r.json()).identity.stock_id).toBe(d.ref)
  }
  // The decoded URL itself opens the public page (served by the API host from the built SPA).
  await p.goto(decoded[0].url)
  await expect(p.getByRole('heading', { level: 1 })).toBeVisible()
  await anon.close()
})
