# Block Blast Helper

แอป Android ต้นแบบสำหรับ Block Blast Adventure Master ใช้ภาพหน้าจอเพื่ออ่านกระดาน 8×8 คำนวณลำดับวางบล็อก และแสดงคำแนะนำบนหน้าต่างลอย พร้อมโหมดลากอัตโนมัติผ่าน Android Accessibility

> **สถานะ: Experimental / 0.1.0** — พิกัดและสีตรวจจับอ้างอิงจากภาพเกมตัวอย่างแนวตั้ง ยังต้องทดสอบและปรับเทียบกับโทรศัพท์จริงก่อนใช้ AUTO

## Source

ดาวน์โหลด [BlockBlastHelper-Source.tar.xz](./BlockBlastHelper-Source.tar.xz) แล้วแตกไฟล์ด้วย `tar -xJf BlockBlastHelper-Source.tar.xz` จะได้โฟลเดอร์ `BlockBlastHelper` สำหรับเปิดใน Android Studio

## Build APK ผ่าน GitHub Actions

เมื่อ push ไปยัง `main` หรือเปิด Pull Request ระบบจะ build `assembleDebug` และแนบ APK เป็น Actions artifact

1. เปิดแท็บ **Actions**
2. เลือก workflow **Android Debug APK**
3. เปิด run ล่าสุดที่สำเร็จ
4. ดาวน์โหลด artifact ชื่อ `BlockBlastHelper-debug-apk`

สามารถสั่ง build เองได้จาก **Actions → Android Debug APK → Run workflow**

## Build ในเครื่อง

ต้องมี JDK 17, Android SDK Platform 35, Android Build Tools 35.0.0 และ Gradle 8.7

```bash
tar -xJf BlockBlastHelper-Source.tar.xz
cd BlockBlastHelper
gradle assembleDebug
```

APK จะอยู่ที่ `app/build/outputs/apk/debug/app-debug.apk`

## วิธีใช้

1. เปิด Block Blast Helper และอนุญาตจับภาพหน้าจอ
2. เปิดบริการ Accessibility ของ Block Blast Helper ในการตั้งค่า Android
3. อนุญาตแสดงทับแอปอื่นและเปิดปุ่มลอย
4. เปิดเกมไปยังหน้าที่มีกระดานและชิ้นส่วนครบ 3 ชิ้น
5. กด **สแกน** แล้วตรวจคำแนะนำ
6. กด **AUTO** เฉพาะเมื่อยืนยันว่าแผนตรงกับหน้าจอจริง

## ข้อจำกัด

- รองรับรูปแบบกระดาน 8×8 ตามภาพอ้างอิง ไม่ใช่ตัวตรวจจับอเนกประสงค์
- หากเกมเปลี่ยนตำแหน่งกระดาน แถบชิ้นส่วน ขนาด UI หรือมีโฆษณาทับหน้าจอ อาจอ่านตำแหน่งผิด
- ยังไม่มีการสแกนยืนยันผลหลังลากแต่ละชิ้นโดยอัตโนมัติ ให้สแกนใหม่หลังวางเสร็จ
- ยังไม่ได้ทดสอบบนอุปกรณ์จริง จึงไม่รับประกันว่าจะวางถูกต้องในทุกหน้าจอ

## ความเป็นส่วนตัว

การประมวลผลภาพเกิดขึ้นภายในอุปกรณ์ โค้ดรุ่นนี้ไม่มีการส่งภาพหน้าจอหรือข้อมูลเกมไปยังเซิร์ฟเวอร์ภายนอก
