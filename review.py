"""Local photo review. Run field.py draft first to see model proposals."""
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from field import CLASSES, PHOTOS, digest, load_record, photo_ids, photo_image, record_path, write_json


class Review:
    def __init__(self, root):
        self.root = root
        root.title("키오스크 버튼 라벨 검수")
        root.geometry("1100x850")
        self.keys = photo_ids()
        if not self.keys:
            raise ValueError("photos 폴더에 사진이 없습니다.")
        self.index = next((i for i, key in enumerate(self.keys) if not record_path("approved", key).exists()), 0)
        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        ttk.Button(bar, text="이전", command=lambda: self.move(-1)).pack(side="left")
        ttk.Button(bar, text="다음", command=lambda: self.move(1)).pack(side="left")
        ttk.Button(bar, text="파일명 검색 (Ctrl+F)", command=self.search).pack(side="left", padx=(8, 0))
        root.bind("<Control-f>", self.search)
        self.cls = tk.StringVar(value=CLASSES[0])
        ttk.Combobox(bar, values=CLASSES, textvariable=self.cls, state="readonly", width=14).pack(side="left", padx=8)
        ttk.Button(bar, text="승인 저장", command=self.save).pack(side="left")
        self.status = ttk.Label(bar)
        self.status.pack(side="left", padx=12)
        ttk.Label(root, text="박스 추가: 클래스 선택 후 드래그    삭제: 박스 안 우클릭    확대·복귀: 위치에 마우스를 두고 Z    변경 취소: 이전/다음").pack()
        self.canvas = tk.Canvas(root, bg="#282828", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.canvas.bind("<ButtonPress-1>", self.start)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.finish)
        self.canvas.bind("<Button-3>", self.remove)
        root.bind("<Key-z>", self.zoom)
        root.protocol("WM_DELETE_WINDOW", lambda: root.destroy() if self.discard() else None)
        self.load()

    def discard(self):
        return not self.dirty or messagebox.askyesno("변경 확인", "저장하지 않은 변경을 버릴까요?")

    def load(self):
        self.key = self.keys[self.index]
        self.photo = photo_image(self.key)
        self.hash = digest(PHOTOS / self.key)
        approved = record_path("approved", self.key)
        provisional = record_path("provisional", self.key)
        proposal = record_path("drafts", self.key)
        self.boxes, self.state = [], "초안 없음"
        for path, state in ((approved, "승인됨"), (provisional, "팀 기준 확인 대기"), (proposal, "초안")):
            if path.exists():
                self.boxes = load_record(path, self.key)["boxes"]
                self.state = state
                break
        self.dirty = False
        self.anchor = None
        self.focus = None
        self.draw()

    def move(self, delta):
        new_index = min(len(self.keys)-1, max(0, self.index + delta))
        self.go_to(new_index)

    def go_to(self, new_index):
        if new_index == self.index:
            return True
        if not self.discard():
            return False
        self.index = new_index
        self.load()
        return True

    def search(self, event=None):
        dialog = tk.Toplevel(self.root)
        dialog.title("사진 찾기")
        dialog.transient(self.root)
        dialog.geometry(f"660x410+{self.root.winfo_rootx()+30}+{self.root.winfo_rooty()+50}")
        dialog.minsize(420, 280)
        ttk.Label(dialog, text="파일명 또는 경로 일부를 입력하세요.  Enter 또는 더블클릭으로 이동합니다.").pack(anchor="w", padx=12, pady=8)
        query = tk.StringVar(dialog)
        entry = ttk.Entry(dialog, textvariable=query)
        entry.pack(fill="x", padx=12)
        footer = ttk.Frame(dialog)
        footer.pack(side="bottom", fill="x", padx=12, pady=10)
        count = ttk.Label(footer)
        count.pack(side="left")
        scroll = ttk.Scrollbar(dialog)
        scroll.pack(side="right", fill="y", pady=6)
        results = tk.Listbox(dialog, exportselection=False, activestyle="none", yscrollcommand=scroll.set)
        results.pack(fill="both", expand=True, padx=(12, 0), pady=6)
        scroll.config(command=results.yview)
        paths = [key.as_posix() for key in self.keys]
        matches = []

        def refresh(*_):
            term = query.get().strip().replace("\\", "/").casefold()
            matches[:] = [i for i, path in enumerate(paths) if term in path.casefold()]
            if term:
                matches.sort(key=lambda i: self.keys[i].name.casefold() != term)
            results.delete(0, tk.END)
            if matches:
                results.insert(tk.END, *(paths[i] for i in matches))
                results.selection_set(0)
                results.activate(0)
            count.config(text=f"{len(matches)}개 일치" if matches else "일치하는 사진이 없습니다.")
            jump.config(state="normal" if matches else "disabled")

        def open_selected(event=None):
            selected = results.curselection()
            if selected and self.go_to(matches[selected[0]]):
                dialog.destroy()
                self.canvas.focus_set()
            return "break"

        ttk.Button(footer, text="닫기", command=dialog.destroy).pack(side="right")
        jump = ttk.Button(footer, text="이동", command=open_selected)
        jump.pack(side="right", padx=6)
        query.trace_add("write", refresh)
        entry.bind("<Down>", lambda e: results.focus_set())
        results.bind("<Double-Button-1>", open_selected)
        dialog.bind("<Return>", open_selected)
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        refresh()
        dialog.grab_set()
        entry.focus_set()

    def zoom(self, event):
        x = self.canvas.winfo_pointerx() - self.canvas.winfo_rootx()
        y = self.canvas.winfo_pointery() - self.canvas.winfo_rooty()
        self.focus = None if self.focus else self.point(x, y)
        self.anchor = None
        self.draw()

    def draw(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if min(cw, ch) < 2:
            return
        scale = min(cw / self.photo.width, ch / self.photo.height) * (3 if self.focus else 1)
        self.w, self.h = max(1, round(self.photo.width * scale)), max(1, round(self.photo.height * scale))
        cx, cy = self.focus or (.5, .5)
        self.ox, self.oy = round(cw / 2 - cx*self.w), round(ch / 2 - cy*self.h)
        self.display = ImageTk.PhotoImage(self.photo.resize((self.w, self.h), Image.Resampling.BILINEAR))
        self.canvas.delete("all")
        self.canvas.create_image(self.ox, self.oy, image=self.display, anchor="nw")
        for box in self.boxes:
            x1, y1, x2, y2 = box["xyxy"]
            x, y = self.ox + x1*self.w, self.oy + y1*self.h
            self.canvas.create_rectangle(x, y, self.ox + x2*self.w, self.oy + y2*self.h, outline="#00ffff", width=2)
            score = f" {box['score']:.2f}" if "score" in box else ""
            label = box["cls"] + score
            text = self.canvas.create_text(x, y, text=label, anchor="sw", fill="white")
            bg = self.canvas.create_rectangle(self.canvas.bbox(text), fill="#17405b", outline="")
            self.canvas.tag_raise(text, bg)
        self.status.config(text=f"{self.index+1}/{len(self.keys)}  {self.key.as_posix()}   {self.state}   박스 {len(self.boxes)}개")

    def point(self, x, y):
        return (min(1, max(0, (x-self.ox)/self.w)), min(1, max(0, (y-self.oy)/self.h)))

    def start(self, e):
        self.canvas.focus_set()
        self.anchor = self.point(e.x, e.y)

    def drag(self, e):
        if self.anchor is None:
            return
        self.canvas.delete("pending")
        x, y = self.anchor
        self.canvas.create_rectangle(self.ox + x*self.w, self.oy + y*self.h, e.x, e.y,
                                     outline="yellow", width=2, tags="pending")

    def finish(self, e):
        if self.anchor is None:
            return
        x, y = self.point(e.x, e.y)
        a, b = self.anchor
        self.anchor = None
        self.canvas.delete("pending")
        if abs(x-a)*self.w < 3 or abs(y-b)*self.h < 3:
            return
        self.boxes.append({"cls": self.cls.get(), "xyxy": [min(x,a), min(y,b), max(x,a), max(y,b)]})
        self.dirty = True
        self.state = "수정 중"
        self.draw()

    def remove(self, e):
        x, y = self.point(e.x, e.y)
        for i in reversed(range(len(self.boxes))):
            a,b,c,d = self.boxes[i]["xyxy"]
            if a <= x <= c and b <= y <= d:
                del self.boxes[i]
                self.dirty = True
                self.state = "수정 중"
                self.draw()
                return

    def save(self):
        if not self.boxes and not messagebox.askyesno("빈 라벨 승인", "이 사진에 학습 대상 버튼이 하나도 없음을 확인했나요?"):
            return
        if digest(PHOTOS / self.key) != self.hash:
            messagebox.showerror("사진 변경", "검수 중 사진이 변경됐습니다. 다시 열어 주세요.")
            return
        boxes = [{"cls": b["cls"], "xyxy": b["xyxy"]} for b in self.boxes]
        write_json(record_path("approved", self.key), {"image": self.key.as_posix(), "sha256": self.hash,
                                                       "reviewed": True, "boxes": boxes})
        record_path("provisional", self.key).unlink(missing_ok=True)
        self.dirty = False
        self.state = "승인됨"
        self.draw()
        if self.index < len(self.keys)-1:
            self.move(1)
        else:
            messagebox.showinfo("승인 저장", "마지막 사진을 저장했습니다.")


if __name__ == "__main__":
    window = tk.Tk()
    Review(window)
    window.mainloop()
