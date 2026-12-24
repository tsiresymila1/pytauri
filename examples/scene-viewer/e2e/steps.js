(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const report = (payload) =>
    window.__TAURI_INTERNALS__.invoke("plugin:event|emit", { event: "e2e", payload });
  const seen = {};
  const shots = [];
  try {
    const app = window.sceneViewer;
    const { viewer, picker, selection, section, photo, record, walk, presentation } = app;
    const byId = (id) => document.getElementById(id);
    const { canvas } = viewer;
    const shot = () => {
      if (!walk.on) viewer.controls.update();
      viewer.render();
      const copy = Object.assign(document.createElement("canvas"), {
        width: canvas.width,
        height: canvas.height,
      });
      copy.getContext("2d").drawImage(canvas, 0, 0);
      shots.push(copy.toDataURL("image/jpeg", 0.9));
    };
    const set = (id, value) => {
      byId(id).value = value;
      byId(id).dispatchEvent(new Event("input"));
    };
    viewer.pause();
    seen.title = byId("title").textContent;
    seen.stats = byId("stats").textContent;
    seen.schedule = byId("schedule-content").innerText || byId("schedule-content").textContent;
    seen.sunset = byId("sun-set").textContent;
    shot();

    const box = canvas.getBoundingClientRect();
    for (let y = 0.5; y < 0.8 && !seen.hit; y += 0.05) {
      const hit = picker.at(box.left + box.width * 0.45, box.top + box.height * y);
      if (hit?.element != null) {
        seen.hit = hit.element;
        selection.set([hit.element]);
      }
    }
    await sleep(700);
    seen.details = byId("details-content").textContent;
    shot();
    selection.set([]);

    // the edge of the terrace, 7 m, whose corners attract the pointer
    app.toolbox.set("measure");
    const corner = (x, z) => {
      const at = viewer.camera.position.clone().set(x, -0.05, z);
      const page = picker.toPage(at);
      const e = { clientX: box.left + page.x, clientY: box.top + page.y, bubbles: true };
      canvas.dispatchEvent(new PointerEvent("pointerdown", e));
      canvas.dispatchEvent(new PointerEvent("pointerup", e));
    };
    corner(1.06, 3.12);
    corner(7.94, 3.12); // clicks a little inside
    seen.measure = byId("status").textContent;
    app.toolbox.set("select");

    const [first] = document.querySelectorAll("#tree > details > summary > input");
    first.click();
    shot();
    first.click();

    section.plan(0);
    shot();
    section.reset();
    section.set("northSouth", -4.2);
    shot();
    section.reset();
    set("sun-hour", "19.2");
    shot();
    set("sun-hour", "14.5");
    viewer.play();

    byId("add").click();
    viewer.camera.position.multiplyScalar(0.8);
    byId("add").click();
    byId("duration").value = "2";
    await app.video.export("OUT");

    await photo.take("PHOTO");
    seen.photo = byId("status").textContent;

    // on foot, from the lawn to the south wall, which stands at z = 0
    const { camera, controls } = viewer;
    camera.position.set(8.5, 1.6, 6);
    controls.target.set(8.5, 1.6, 0);
    walk.set(true);
    const key = (type, code) => dispatchEvent(new KeyboardEvent(type, { code }));
    const settled = async () => {
      // a slow computer draws one picture per second
      for (let last = null, i = 0; i < 60; i++) {
        const now = camera.position
          .toArray()
          .map((v) => v.toFixed(2))
          .join();
        if (now === last) return;
        last = now;
        await sleep(2000);
      }
    };
    await settled();
    key("keydown", "KeyW");
    await settled();
    key("keyup", "KeyW");
    seen.eyes = Math.round((camera.position.y - viewer.ground) * 100) / 100;
    seen.gap = camera.position.z;
    seen.stood = camera.position.toArray();
    viewer.pause();
    shot();
    viewer.play();
    walk.set(false);

    // a tree and a person on the lawn, a brick wall: with the mouse, then undone
    section.reset();
    viewer.render();
    canvas.setPointerCapture = canvas.releasePointerCapture = () => {}; // these pointers do not exist
    const mouse = (type, x, z, more = {}, y = viewer.ground) => {
      const page = picker.toPage(camera.position.clone().set(x, y, z));
      const at = { clientX: box.left + page.x, clientY: box.top + page.y, bubbles: true };
      canvas.dispatchEvent(new PointerEvent(type, { ...at, ...more }));
    };
    const put = async (kind, x, z) => {
      [...document.querySelectorAll("#library button")].find((b) => b.textContent === kind).click();
      for (let i = 0; i < 60 && !app.place.ghost; i++) await sleep(500); // its model is read
      mouse("pointermove", x, z);
      mouse("pointerdown", x, z);
      mouse("pointerup", x, z);
      await sleep(500);
    };
    await put("Tree", -1.5, 5);
    await put("Walking", 9.5, 4);
    const person = app.editing.object;
    mouse("pointerdown", 9.5, 4, {}, 1.1); // by the chest
    mouse("pointermove", 10.5, 4, { buttons: 1 }, 1.1);
    mouse("pointerup", 10.5, 4, {}, 1.1);
    seen.objects = app.objects.all.map((o) => o.kind).join();
    seen.moved = Math.round(person.position.x * 10) / 10;

    const onWall = picker.toPage(camera.position.clone().set(10.2, 1.2, 0));
    const wall = picker.at(box.left + onWall.x, box.top + onWall.y);
    const part = app.painter.partAt(wall.mesh, wall.element);
    document.querySelector('#finishes button[title="Brick"]').click();
    app.editing.paint(app.painter.everywhere(part.material), { id: "brick" });
    app.toolbox.set("select");
    await sleep(1500);
    seen.painted = app.painter.paints.length;
    await report(JSON.stringify({ saved: true }));
    app.editing.choose(null);
    await sleep(1000);
    viewer.pause();
    shot();
    viewer.play();
    app.selectAll();
    seen.all = selection.ids.length;
    app.deselect();
    for (let i = 0; i < 4; i++) app.editing.history.undo();
    seen.undone = app.objects.all.length + app.painter.paints.length;

    byId("white").click();
    await presentation.set(true);
    await sleep(1500);
    viewer.pause();
    shot();
    viewer.play();
    seen.presenting = getComputedStyle(document.querySelector("aside")).display === "none";
    await record.start("FILM");
    const start = performance.now();
    for (let i = 0; i < 20; i++) {
      camera.position.x += 0.1;
      viewer.redraw();
      await sleep(100);
    }
    seen.filmed = (performance.now() - start) / 1000;
    await record.stop();
    await presentation.set(false);
    byId("white").click();
  } catch (e) {
    seen.error = String(e) + " " + e.stack;
  }
  await report(
    JSON.stringify({
      backend: document.getElementById("view").dataset.api,
      ...seen,
      status: document.getElementById("status").textContent,
      shots,
    }),
  );
})();
