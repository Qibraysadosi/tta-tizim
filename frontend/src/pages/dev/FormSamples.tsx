/** Parts of the settings and import pages: forms that say what follows from a choice, and strips that have to be read. */
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ChoiceCards } from "@/components/ui/ChoiceCards";
import { CopyButton } from "@/components/ui/CopyButton";
import { Select, TextField } from "@/components/ui/fields";
import { Notice } from "@/components/ui/Notice";
import { NumberField } from "@/components/ui/NumberField";
import { Switch } from "@/components/ui/Switch";

const COURSES = [
  { value: "1", label: "Buxgalteriya", group: "Ofis kasblari" },
  { value: "2", label: "Kompyuter savodxonligi", group: "Ofis kasblari" },
  { value: "5", label: "Massaj", group: "Xizmat ko'rsatish" },
];

export function FormSamples() {
  const [hours, setHours] = useState(60);
  const [isOn, setOn] = useState(true);
  const [answer, setAnswer] = useState<"yes" | "no" | null>("no");
  return (
    <>
      <Notice busy title="Raqamlar qayta hisoblanmoqda">
        Bir necha soniyadan keyin hamma sahifada yangi raqamlar chiqadi.
      </Notice>
      <Notice tone="warn" title="Aynan shu fayl avval yuklangan" action={<Button>Baribir qayta yuklash</Button>}>
        Natijasi quyida.
      </Notice>
      <Card title="Forma">
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-5">
            <NumberField
              label="Kamida necha soat qatnashish kerak"
              unit="soat"
              value={hours}
              onChange={setHours}
              error={hours > 0 ? null : "0 dan katta son yozing."}
              hint="Bundan kam qatnashgan o'quvchi imtihonga qo'yilmaydi."
            />
            <Select label="Kurs" options={COURSES} hint="Masalan: Massaj, massaj kursi" />
            <div className="flex items-center gap-2.5">
              <span className="w-10 text-center text-[1.75rem] leading-none">👍</span>
              <Select hideLabel label="👍 nimani bildiradi" className="flex-1" options={[{ value: "k", label: "Keladi" }]} />
            </div>
            <div className="flex items-end gap-2">
              <div className="flex-1">
                <TextField label="Faqat bir marta ko'rinadi" defaultValue="namuna-0000" readOnly />
              </div>
              <CopyButton text="namuna-0000" label="Nusxalash" />
            </div>
          </div>
          <div className="space-y-5">
            <Switch label="Bu qoida ishlasin" hint="O'chirsangiz, «bor» soni kamayadi." checked={isOn} onChange={setOn} />
            <ChoiceCards
              showLabel
              label="Bu to'liq ro'yxatmi?"
              value={answer}
              onChange={setAnswer}
              choices={[
                { value: "no", label: "Yo'q, faqat bir qismi", text: "Faylda yo'q odamlar joyida qoladi." },
                { value: "yes", label: "Ha, to'liq ro'yxat", text: "Faylda yo'q odamlar hisobdan chiqadi." },
              ]}
            />
          </div>
        </div>
      </Card>
    </>
  );
}
