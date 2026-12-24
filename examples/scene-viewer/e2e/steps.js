// What e2e/drive.py does in the page: "OUT", "PHOTO", "FILM" and "PROJECT" become file names.
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const report = (payload) =>
    window.__TAURI_INTERNALS__.invoke("plugin:event|emit", { event: "e2e", payload });
  const seen = {};
  const shots = [];
  try {
    const app = window.sceneViewer;
    const { viewer, picker, selection, section, editing, walk, record } = app;
    const { canvas, camera, controls } = viewer;
    // macOS stops the frames of a window that another one covers: a timer takes over
    const frame = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (call) => {
      let done = false;
      const once = (time) => done || ((done = true), call(time));
      frame(once);
      return setTimeout(() => once(performance.now()), 50);
    };
    viewer.pause();
    viewer.play();
    const byId = (id) => document.getElementById(id);
    const at = (x, y, z) => camera.position.clone().set(x, y, z);
    const shot = () => {
      viewer.pause();
      viewer.render();
      const { width, height } = canvas;
      const copy = Object.assign(document.createElement("canvas"), { width, height });
      copy.getContext("2d").drawImage(canvas, 0, 0);
      shots.push(copy.toDataURL("image/jpeg", 0.9));
      viewer.play();
    };
    /** The camera, or a walker, has stopped: the same place some frames later, however long
     * these take. */
    const settled = async () => {
      for (let last = null, i = 0; i < 80; i++) {
        const now = camera.position
          .toArray()
          .map((v) => v.toFixed(2))
          .join();
        if (now === last) return;
        last = now;
        await sleep(300);
        for (let k = 0; k < 6; k++) await new Promise(requestAnimationFrame);
      }
    };
    const box = canvas.getBoundingClientRect();
    canvas.setPointerCapture = canvas.releasePointerCapture = () => {}; // these pointers do not exist
    const mouse = (type, x, y, z, more = {}) => {
      const page = picker.toPage(at(x, y, z));
      const place = { clientX: box.left + page.x, clientY: box.top + page.y, bubbles: true };
      canvas.dispatchEvent(new PointerEvent(type, { ...place, ...more }));
    };
    const click = (...place) => {
      mouse("pointerdown", ...place);
      mouse("pointerup", ...place);
    };

    seen.title = byId("title").textContent;
    seen.stats = byId("stats").textContent;
    seen.schedule = byId("schedule-content").textContent;
    seen.sunset = byId("sun-set").textContent;
    await settled(); // the camera arrives
    shot();

    click(10.2, 1.2, 0); // the south wall
    const details = byId("details-content");
    for (let i = 0; i < 60 && !details.textContent.includes("GUID"); i++) await sleep(500);
    seen.details = byId("details-content").textContent;
    shot();
    app.deselect();

    // the edge of the terrace, 7 m, whose corners attract the pointer
    app.toolbox.set("measure");
    click(1.06, -0.05, 3.12); // clicks a little inside
    click(7.94, -0.05, 3.12);
    seen.measure = byId("status").textContent;
    app.toolbox.set("select");

    section.plan(0);
    await settled();
    shot();
    section.reset();
    await settled();
    section.set("northSouth", -4.2);
    shot();
    section.reset();
    await settled();

    // a film of two views, from the afternoon to the evening
    app.film.set(true);
    app.film.add();
    camera.position.multiplyScalar(0.8);
    app.sun.hour = 19;
    app.film.add();
    app.film.path.viewpoints[0].seconds = 1;
    byId("video-size").value = "1280x720";
    app.film.refresh();
    await app.film.export();
    await window.keepFilm("OUT");
    app.sun.hour = 14.5;
    app.film.set(false);
    await app.photo.take("PHOTO");

    // on foot, from the lawn to the south wall, which stands at z = 0
    camera.position.set(8.5, 1.6, 6);
    controls.target.set(8.5, 1.6, 0);
    walk.set(true);
    const key = (type, code) => dispatchEvent(new KeyboardEvent(type, { code }));
    await settled();
    key("keydown", "KeyW");
    await settled();
    key("keyup", "KeyW");
    seen.eyes = Math.round((camera.position.y - viewer.ground) * 100) / 100;
    seen.gap = camera.position.z;
    shot();
    walk.set(false);
    section.reset();
    await settled();

    // a tree and a person on the lawn, put with the mouse; the person is then dragged
    const put = async (kind, x, z) => {
      [...document.querySelectorAll("#library button")].find((b) => b.textContent === kind).click();
      for (let i = 0; i < 60 && !app.place.ghost; i++) await sleep(500); // its model is read
      mouse("pointermove", x, viewer.ground, z);
      click(x, viewer.ground, z);
      await sleep(500);
    };
    await put("Tree", -0.5, 4.5);
    await put("Walking", 9.5, 3);
    const person = editing.object;
    mouse("pointerdown", 9.5, 1.1, 3); // by the chest
    mouse("pointermove", 10.5, 1.1, 3, { buttons: 1 });
    mouse("pointerup", 10.5, 1.1, 3);
    seen.objects = app.objects.all.map((o) => o.kind).join();
    seen.moved = Math.round(person.position.x * 10) / 10;

    // the south wall: bricks, taller, a copy beside; the terrace goes away
    const wall = picker.at(
      box.left + picker.toPage(at(10.2, 1.2, 0)).x,
      box.top + picker.toPage(at(10.2, 1.2, 0)).y,
    );
    const part = app.painter.partAt(wall.mesh, wall.element);
    app.painting.paint(app.painter.everywhere(part.material), { id: "brick" });
    selection.set([wall.element]);
    const pose = editing.pose;
    pose.size.y = 1.5;
    editing.drag(pose);
    editing.drop();
    seen.tall = Math.round(Number(byId("pose-h").value) * 100) / 100;
    await editing.duplicate();
    const terrace = app.building.elements.find((e) => e.name === "Terrace");
    selection.set([terrace.id]);
    dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace" }));
    seen.hidden = [...app.visibility.hidden].length;
    await app.lightRooms();
    seen.lamps = app.objects.all.filter((o) => o.kind === "lamp:bulb").length;
    app.deselect();
    await sleep(1500);
    seen.painted = app.painter.paints.length;
    shot();

    // night, rain, and what the project keeps of all this
    app.sun.hour = 22.5;
    app.weather.set("rain", 0.8);
    app.project.touch();
    await sleep(1500);
    shot();
    await app.project.saveAs("PROJECT");
    await report(JSON.stringify({ saved: true }));
    app.selectAll();
    seen.all = selection.ids.length;
    app.deselect();
    while (editing.history.canUndo) editing.history.undo();
    seen.undone = app.objects.all.length + app.painter.paints.length + app.visibility.hidden.size;
    app.weather.set("clear", 0.6);

    await app.presentation.set(true);
    await sleep(1500);
    seen.presenting = getComputedStyle(byId("panel")).visibility === "hidden";
    shot();
    await record.start();
    const start = performance.now();
    for (let i = 0; i < 20; i++) {
      camera.position.x += 0.1;
      viewer.redraw();
      await sleep(100);
    }
    seen.filmed = (performance.now() - start) / 1000;
    await record.stop();
    await window.keepFilm("FILM");
    await app.presentation.set(false);

    await window.openFile("PROJECT");
    seen.reopened = `${app.objects.all.length} ${app.painter.paints.length} ${app.visibility.hidden.size}`;
  } catch (e) {
    seen.error = `${e} ${e.stack}`;
  }
  const { api } = document.getElementById("view").dataset;
  const status = document.getElementById("status").textContent;
  await report(JSON.stringify({ backend: api, ...seen, status, shots }));
})();
