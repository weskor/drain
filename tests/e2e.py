#!/usr/bin/env python3
"""Runs the built program on throwaway projects and checks what it says, removes and leaves alone.
Usage: tests/e2e.py [path/to/drain [test name...]]"""
import fcntl, os, pty, select, shlex, shutil, subprocess, sys, tempfile, time, traceback
from concurrent.futures import ThreadPoolExecutor

DRAIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./drain")
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
TAG = "Signature: 8a477f597d28d172789f06886806bc55\n# This file is a cache directory tag created by cargo.\n"
tests = []
def test(f): tests.append(f); return f
def eq(a, b): assert a == b, f"{a!r} != {b!r}"
def there(*p): return os.path.lexists(os.path.join(*p))

def git(d, *a):
    return subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True, env=ENV).stdout

def put(path, data="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: f.write(data)

def cargo(d, name="target"):
    """A cargo target folder with something in it."""
    t = os.path.join(d, name); put(t + "/CACHEDIR.TAG", TAG); put(t + "/.rustc_info.json"); put(t + "/debug/.cargo-lock", ""); put(t + "/debug/deps/lib.rlib", "y" * 50_000); return t

class Lab:
    def __enter__(self): self.dir = os.path.realpath(tempfile.mkdtemp(prefix="drain-test-")); return self
    def __exit__(self, *_): shutil.rmtree(self.dir, ignore_errors=True)
    def project(self, name="one", ignore="target\nnode_modules\n"):
        d = os.path.join(self.dir, name); os.makedirs(d); git(d, "init", "-q", "-b", "main")
        put(d + "/.gitignore", ignore); put(d + "/src/main.rs", "code"); git(d, "add", "-A"); git(d, "commit", "-qm", "first"); return d
    def run(self, *a, **k):
        # A session of its own has no terminal to ask on.
        r = subprocess.run([DRAIN, *a], cwd=k.pop("cwd", self.dir), capture_output=True, text=True, timeout=30, start_new_session=True, env={**ENV, "HOME": self.dir, "DRAIN_TEMP": self.dir + "/temp", "XDG_STATE_HOME": self.dir + "/state"}, **k)
        return r.returncode, r.stdout, r.stderr
    def asked(self, answer, *a):
        pid, fd = pty.fork()
        if pid == 0: os.chdir(self.dir); os.execve(DRAIN, [DRAIN, *a], {**ENV, "TERM": "dumb", "HOME": self.dir, "DRAIN_TEMP": self.dir + "/temp", "XDG_STATE_HOME": self.dir + "/state"})
        out = b""; sent = False; end = time.time() + 15
        while time.time() < end:
            if select.select([fd], [], [], .1)[0]:
                try: d = os.read(fd, 4096)
                except OSError: break
                if not d: break
                out += d
            if b"[y/N]" in out and not sent: os.write(fd, answer); sent = True
        code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]); os.close(fd); return code, out.decode()

@test
def looking_changes_nothing():
    with Lab() as l:
        d = l.project(); cargo(d); before = os.stat(d + "/.git/index").st_mtime_ns; os.utime(d + "/src/main.rs")
        rc, out, err = l.run("."); eq((rc, err), (0, "")); assert "~/one" in out and "project" in out, out
        assert there(d, "target/debug/deps/lib.rlib"); eq(os.stat(d + "/.git/index").st_mtime_ns, before)

@test
def clean_removes_only_the_build_folders():
    with Lab() as l:
        d = l.project(); cargo(d); cargo(d + "/crates/deep"); put(d + "/web/package.json"); put(d + "/web/node_modules/a/i.js"); put(d + "/web/node_modules/b/node_modules/c/i.js"); put(d + "/.env", "secret")
        rc, out, err = l.run("clean", "--yes", "one"); eq((rc, err), (0, "")); eq(out.count("\n"), 7)
        for gone in ("target", "crates/deep/target", "web/node_modules"): assert not there(d, gone), gone
        for kept in ("src/main.rs", ".env", "web/package.json", ".gitignore", "crates/deep"): assert there(d, kept), kept
        eq(git(d, "log", "--oneline").count("\n"), 1); eq(l.run("clean", "-y", "one")[:2], (0, "Nothing to remove.\n"))

@test
def folders_that_only_look_like_builds_stay():
    with Lab() as l:
        plain = l.project("plain"); put(plain + "/target/notes.txt")                         # no mark of cargo
        loose = l.project("loose", ignore=""); cargo(loose)                                  # git does not ignore it
        kept = l.project("kept"); cargo(kept); put(kept + "/target/mine.txt"); git(kept, "add", "-f", "target/mine.txt")
        odd = l.project("odd"); cargo(odd + "/[ab]"); put(odd + "/[ab]/target/mine"); git(odd, "add", "-f", ":(literal)[ab]/target/mine")
        nopkg = l.project("nopkg"); put(nopkg + "/node_modules/a/i.js")                       # no package.json beside it
        names = ["plain", "loose", "kept", "odd", "nopkg"]
        eq(l.run("clean", "-y", *names)[:2], (0, "Nothing to remove.\n"))
        for d in (plain, loose, kept, odd + "/[ab]"): assert there(d, "target"), d
        assert there(nopkg, "node_modules/a/i.js")

@test
def links_are_never_followed():
    with Lab() as l:
        precious = os.path.join(l.dir, "precious"); put(precious + "/CACHEDIR.TAG"); put(precious + "/photo")
        a = l.project("a"); os.symlink(precious, a + "/target")
        b = l.project("b"); t = cargo(b); os.symlink(precious, t + "/debug/out"); os.symlink(precious, t + "/link"); os.symlink(precious + "/photo", t + "/debug/photo")
        os.symlink(precious, b + "/elsewhere")
        eq(l.run("clean", "-y", "a", "b")[0], 0); assert there(a, "target") and not there(b, "target")
        assert there(precious, "photo") and there(precious, "CACHEDIR.TAG") and there(b, "elsewhere")

@test
def a_project_inside_a_project_is_its_own():
    with Lab() as l:
        d = l.project("outer", ignore="target\ninner\n"); inner = l.project("outer/inner"); cargo(inner); cargo(d)
        eq(l.run("clean", "-y", "outer")[0], 0); assert there(inner, "target") and not there(d, "target")

@test
def worktrees_are_found_and_judged():
    with Lab() as l:
        d = l.project("work/one"); wt = lambda n: os.path.join(l.dir, "away", n)
        for n in ("done", "changed", "ahead", "gone", "loose file"): git(d, "worktree", "add", "-q", "-b", n.replace(" ", "-"), wt(n)); cargo(wt(n))
        put(wt("changed") + "/src/main.rs", "other"); put(wt("loose file") + "/new.rs"); put(wt("ahead") + "/x"); git(wt("ahead"), "add", "-A"); git(wt("ahead"), "commit", "-qm", "second"); shutil.rmtree(wt("gone"))
        rc, out, _ = l.run("work"); eq(rc, 0); row = {x.split("~/")[1]: x for x in out.splitlines() if "~/" in x}
        assert "finished" in row["away/done"] and "1 uncommitted" in row["away/changed"] and "1 uncommitted" in row["away/loose file"] and "1 commit only here" in row["away/ahead"], out
        assert "away/gone" not in out and "1 finished worktree" in out, out
        eq(l.run("--finished", "--paths", "work")[1], wt("done") + "\n")
        eq(l.run("clean", "-y", wt("done"))[0], 0); assert not there(wt("done"), "target") and there(wt("done"), "src/main.rs") and there(wt("changed"), "target")

@test
def a_build_in_use_stays():
    with Lab() as l:
        d = l.project("a"); t = cargo(d)
        with open(t + "/debug/.cargo-lock") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX); rc, out, err = l.run("clean", "-y", "a"); eq(rc, 1); assert "cargo is building" in err and "Removed 0 B" in out, (out, err)
        assert there(t, "debug/deps/lib.rlib")
        if not os.path.isdir("/proc/self"): return
        shutil.copy(shutil.which("sleep"), t + "/debug/app")
        for args, cwd in (([t + "/debug/app", "30"], "/"), (["sleep", "30"], t + "/debug")):
            p = subprocess.Popen(args, cwd=cwd); time.sleep(.2); rc, _, err = l.run("clean", "-y", "a"); p.kill(); p.wait(); eq(rc, 1); assert "is running in it" in err, err
            assert there(t, "debug/deps/lib.rlib")
        eq(l.run("clean", "-y", "a")[0], 0); assert not there(t)

@test
def it_asks_first():
    with Lab() as l:
        d = l.project("a"); cargo(d)
        rc, out, _ = l.run("clean", "a"); eq(rc, 130); assert "Nothing was removed" in out and there(d, "target")   # no terminal
        for no in (b"n\n", b"\n", b"\x04"): rc, out = l.asked(no, "clean", "a"); eq(rc, 130); assert there(d, "target"), out
        rc, out = l.asked(b"y\n", "clean", "a"); eq(rc, 0); assert "Removed" in out and not there(d, "target"), out

@test
def it_shows_how_far_it_is():
    with Lab() as l:
        d = l.project("a"); t = cargo(d); os.symlink(l.project("b"), t + "/debug/away")
        for i in range(9000): put(f"{t}/debug/d{i % 40}/f{i}")
        rc, out = l.asked(b"y\n", "clean", "a"); eq(rc, 0); assert "Removing 1 of 1: ~/a/target" in out and ", 0%" in out and "Removed ~/a/target" in out, out
        assert len(set(x.split("%")[0] for x in out.split(", ") if "%" in x)) >= 3, out
        assert not there(t) and there(l.dir, "b/src/main.rs"); cargo(d); rc, out, err = l.run("clean", "-y", "a"); eq((rc, err), (0, "")); assert "\r" not in out

@test
def one_wrong_name_stops_everything():
    with Lab() as l:
        d = l.project("a"); cargo(d); os.mkdir(l.dir + "/plain")
        for bad in ("nope", "plain", ".", "a/src", "a/target"): rc, _, err = l.run("clean", "-y", "a", bad); eq(rc, 2); assert "nothing was removed" in err and there(d, "target"), bad
        for words in (["clean", "--yes"], ["--days", "x"], ["--days"], ["clean", "--paths", "a"], ["--what"], ["--yes"], ["clean", ""]): eq(l.run(*words)[0], 2)
        assert there(d, "target")

@test
def a_removal_cut_short_can_be_finished():
    if os.getuid() == 0: return
    with Lab() as l:
        d = l.project("a"); t = cargo(d); os.chmod(t + "/debug/deps", 0o500); rc, _, err = l.run("clean", "-y", "a"); eq(rc, 1); assert "left ~/a/target" in err and there(t, "CACHEDIR.TAG"), err
        os.chmod(t + "/debug/deps", 0o700); eq(l.run("clean", "-y", "a")[0], 0); assert not there(t)

@test
def sizes_match_du():
    with Lab() as l:
        d = l.project("a"); t = cargo(d)
        for i in range(60): put(f"{t}/debug/build/p{i % 7}/q{i % 5}/r/s/f{i}", "z" * (i * 997))
        os.link(t + "/debug/deps/lib.rlib", t + "/debug/lib.rlib"); os.symlink("/usr", t + "/usr")
        os.sync(); kb = int(subprocess.run(["du", "-sk", t], capture_output=True, text=True).stdout.split()[0]); out = l.run("clean", "a")[1].split()
        shown = float(out[0]) * {"kB": 1e3, "MB": 1e6}[out[1]]; assert abs(shown - kb * 1024) <= max(100_000 if out[1] == "MB" else 1000, .02 * kb * 1024), (out[:2], kb)

def age(t, days):
    """Makes everything in `t` look as if it was built `days` ago."""
    at = time.time() - days * 86400
    for r, ds, fs in os.walk(t, topdown=False):
        for n in fs + ds: os.utime(os.path.join(r, n), (at, at), follow_symlinks=False)
    os.utime(t, (at, at))

def merged(l, d, name, how="merge"):
    """A worktree whose one commit went into main."""
    w = os.path.join(l.dir, "away", name); git(d, "worktree", "add", "-q", "-b", name, w); put(f"{w}/{name}.rs", name); git(w, "add", "-A"); git(w, "commit", "-qm", name); cargo(w)
    if how == "merge": git(d, "merge", "-q", name)
    if how == "squash": git(d, "merge", "-q", "--squash", name); git(d, "commit", "-qm", "squashed " + name)
    return w

def wait_gone(path):
    end = time.time() + 10
    while there(path) and time.time() < end: time.sleep(.05)
    assert not there(path), path

@test
def it_suggests_and_clears_what_it_suggested():
    with Lab() as l:
        old = l.project("code/deep/old"); age(cargo(old), 40); new = l.project("code/new"); cargo(new); done = merged(l, new, "done"); l.project("code/none")
        loose = cargo(l.dir + "/.cache", "spare-target"); age(loose, 20); tmp = cargo(l.dir + "/temp/x", "tgt"); age(tmp, 20); fresh = cargo(l.dir + "/.cache", "fresh-target")
        fake = l.dir + "/.cache/fake"; put(fake + "/.rustc_info.json"); put(fake + "/CACHEDIR.TAG", "mine"); age(fake, 99); hidden = l.project(".hidden/p"); age(cargo(hidden), 99)
        rc, out, err = l.run(); eq((rc, err), (0, "")); row = {x.split("~/")[1]: x for x in out.splitlines() if "~/" in x}
        eq(set(row), {"code/deep/old", "away/done", ".cache/spare-target", "temp/x/tgt"}); assert "not built for 40 days" in row["code/deep/old"] and "merged" in row["away/done"] and "in 2 places" in out, out
        assert "code/deep/old" not in l.run("--days", "41")[1]
        eq(l.run("clean")[0], 130); assert there(loose) and there(old, "target")                        # no terminal, so no
        rc, out = l.asked(b"n\n", "clean"); eq(rc, 130); assert there(loose) and there(old, "target")
        rc, out = l.asked(b"y\n", "clean"); assert rc == 0, out
        for gone in (old + "/target", done + "/target", loose, tmp): assert not there(gone), gone
        for kept in (new + "/target", fresh, fake, hidden + "/target", old + "/src/main.rs", done + "/done.rs"): assert there(kept), kept
        assert "Nothing to suggest" in l.run()[1]

@test
def loose_folders_need_cargos_own_mark():
    with Lab() as l:
        a = cargo(l.dir + "/x", "tgt"); eq(l.run("clean", "-y", a)[0], 0); assert not there(a)
        b = cargo(l.dir + "/x", "tgt"); put(b + "/CACHEDIR.TAG", "Signature: 8a477f597d28d172789f06886806bc55\n# by someone else"); eq(l.run("clean", "-y", b)[0], 2); assert there(b, "debug")
        d = l.project("p", ignore=""); c = cargo(d, "tgt"); eq(l.run("clean", "-y", c)[0], 2); assert there(c, "debug")

@test
def merged_means_merged():
    with Lab() as l:
        d = l.project("one"); names = {}
        for n, how in (("plain", "merge"), ("squashed", "squash"), ("open", "no"), ("undone", "squash")): names[n] = merged(l, d, n, how)
        git(d, "rm", "-q", "undone.rs"); git(d, "commit", "-qm", "take it back")
        dirty = merged(l, d, "dirty"); put(dirty + "/dirty.rs", "more")
        eq(set(l.run("--finished", "--paths", "one")[1].split()), {names["plain"], names["squashed"]})

@test
def a_merge_clears_the_merged_worktrees():
    with Lab() as l:
        d = l.project("one"); cargo(d); conf = l.dir + "/gitconfig"; fresh = l.dir + "/away/fresh"; done = merged(l, d, "done", "no"); squashed = merged(l, d, "squashed", "squash"); still = merged(l, d, "still", "no"); busy = merged(l, d, "busy", "squash")
        git(d, "worktree", "add", "-q", "-b", "fresh", fresh); cargo(fresh)                             # made just now: its work is still to come
        put(d + "/hooks/post-merge", "#!/bin/sh\necho own > ran\n"); os.chmod(d + "/hooks/post-merge", 0o755); git(d, "config", "core.hooksPath", "hooks")
        if tuple(map(int, subprocess.run(["git", "version"], capture_output=True, text=True).stdout.split()[2].split(".")[:2])) < (2, 54): return
        env = {**ENV, "HOME": l.dir, "DRAIN_TEMP": l.dir + "/temp", "XDG_STATE_HOME": l.dir + "/state", "GIT_CONFIG_GLOBAL": conf}
        put(conf, f'[user]\nname=t\nemail=t@t\n[hook "drain"]\nevent=post-merge\ncommand={DRAIN} after-merge\n')
        p = subprocess.Popen(["sleep", "30"], cwd=busy)
        try:
            r = subprocess.run(["git", "merge", "-q", "--no-edit", "done"], cwd=d, env=env, capture_output=True, text=True, timeout=20); eq(r.returncode, 0); assert "~/away/done" in r.stderr and "~/away/squashed" in r.stderr, r.stderr
            wait_gone(done + "/target"); wait_gone(squashed + "/target"); time.sleep(.3)
        finally: p.kill(); p.wait()
        for kept in (d, still, busy, fresh): assert there(kept, "target/debug/deps/lib.rlib"), kept
        assert there(d, "ran") and there(done, "done.rs") and "Removed" in open(l.dir + "/state/drain/log").read(); eq(git(d, "status", "--porcelain", "done.rs"), "")

class Term:
    """`drain clean` in a real terminal: a tmux of its own."""
    def __init__(self, lab, args="clean", cols=90, rows=16):
        self.sock = f"{os.path.basename(lab.dir)}-{time.monotonic_ns()}"; self.rc = lab.dir + "/rc"; put(lab.dir + "/go.sh", f"echo above\n{shlex.quote(DRAIN)} {args}\necho $? > {self.rc}.tmp; mv {self.rc}.tmp {self.rc}\nstty -a | grep -ow -e '-*echo' ; exec sleep 60\n")
        env = {**ENV, "HOME": lab.dir, "DRAIN_TEMP": lab.dir + "/temp"}; env.pop("TMUX", None)
        subprocess.run(["tmux", "-L", self.sock, "-f", "/dev/null", "new-session", "-d", "-x", str(cols), "-y", str(rows), "-c", lab.dir, "sh go.sh"], env=env, check=True)
    def __enter__(self): return self
    def __exit__(self, *_): self.tmux("kill-server")
    def tmux(self, *a): return subprocess.run(["tmux", "-L", self.sock, *a], capture_output=True, text=True).stdout
    def screen(self): return self.tmux("capture-pane", "-p")
    def keys(self, *k): self.tmux("send-keys", *k)
    def until(self, *texts):
        end = time.time() + 15
        while time.time() < end:
            s = self.screen()
            if all(t in s for t in texts): return s
            time.sleep(.03)
        raise AssertionError(f"waited for {texts}; screen was:\n{self.screen()}")
    def end(self):
        end = time.time() + 15
        while not there(self.rc) and time.time() < end: time.sleep(.03)
        return int(open(self.rc).read()), self.until("above", "echo")

def spare(l, *names):
    out = []
    for i, n in enumerate(names): p = l.project(n); put(p + "/target/debug/more", "z" * 400_000 * (len(names) - i)); cargo(p); age(p + "/target", 30); out.append(p)
    return out

@test
def the_checklist_removes_only_what_is_ticked():
    with Lab() as l:
        a, b, c = spare(l, "aa", "bb", "cc")
        with Term(l) as t:
            s = t.until("3 of 3 selected", "enter remove"); assert s.index("~/aa") < s.index("~/bb") < s.index("~/cc") and "not built for 30 days" in s, s
            t.keys("Down", "Space"); t.until("2 of 3 selected", "[ ]"); t.keys("Enter"); t.until("in 2 places", "y yes"); assert there(a, "target")
            t.keys("Enter"); t.until("space select"); assert there(a, "target")                 # a second Enter is not a yes
            t.keys("Enter"); t.until("y yes"); t.keys("y"); s = t.until("enter close"); eq(s.count("removed"), 3); t.keys("Enter")
            rc, s = t.end(); eq(rc, 0); assert "-echo" not in s and "Removed ~/aa/target" in s and "bb" not in s and "in all" in s, s
        assert not there(a, "target") and there(b, "target/debug/more") and not there(c, "target") and there(a, "src/main.rs")

@test
def leaving_the_checklist_removes_nothing():
    with Lab() as l:
        a, = spare(l, "aa")
        for keys in (["q"], ["Escape"], ["C-c"], ["Space", "Enter", "q"], ["Enter", "n", "q"]):
            if there(l.dir, "rc"): os.remove(l.dir + "/rc")
            with Term(l) as t:
                t.until("1 of 1 selected")
                for k in keys: t.keys(k); time.sleep(.05)
                rc, s = t.end(); eq(rc, 130); assert "Nothing was removed" in s, s
            assert there(a, "target/debug/more"), keys

@test
def the_checklist_checks_again():
    with Lab() as l:
        a, b = spare(l, "aa", "bb")
        with Term(l) as t:
            t.until("2 of 2 selected"); put(a + "/target/debug/new"); t.keys("Enter"); t.until("y yes"); t.keys("y")
            s = t.until("enter close", "left 1 place alone", "left: something was built in it just now"); t.keys("q"); rc, s = t.end(); eq(rc, 1); assert "drain: left ~/aa/target" in s, s
        assert there(a, "target/debug/new") and not there(b, "target")

@test
def a_removal_can_be_stopped_and_finished():
    with Lab() as l:
        a, b = spare(l, "aa", "bb"); big = a + "/target/debug/d"
        for d in range(100): os.makedirs(f"{big}{d}")
        for i in range(100_000):
            with open(f"{big}{i % 100}/{i}", "wb", 0) as f:
                if i // 100 % 10 == 0: f.write(b"x")
        age(a + "/target", 30)
        with Term(l) as t:
            t.until("2 of 2 selected"); t.keys("Enter"); t.until("y yes"); t.keys("y"); t.until("q stop"); t.keys("q"); t.until("enter close"); t.keys("Enter"); rc, s = t.end()
        eq(rc, 130); assert "stopped part-way" in s and there(a, "target/CACHEDIR.TAG") and there(b, "target/debug/more"), s
        whole = there(a, "target/debug/more") and sum(len(os.listdir(f"{big}{d}")) for d in range(100)) == 100_000
        eq("Removed 0 B" in s, whole)                                                       # it counts what went before the stop
        eq(l.run("clean", "-y", "aa")[0], 0); assert not there(a, "target")

@test
def the_checklist_fits_any_window():
    with Lab() as l:
        spare(l, *[f"p{i:02}" for i in range(20)])
        with Term(l, cols=60, rows=10) as t:
            s = t.until("20 of 20 selected"); assert "~/p19" not in s; t.keys("End"); t.until("~/p19"); t.tmux("resize-window", "-x", "24", "-y", "5"); time.sleep(.3); t.until("drain", "p19"); t.tmux("resize-window", "-x", "90", "-y", "30"); t.until("~/p00", "~/p19", "q quit"); t.keys("q"); eq(t.end()[0], 130)

@test
def odd_names():
    with Lab() as l:
        d = l.project("a b\n\x1b[31mc"); cargo(d); rc, out, _ = l.run("."); eq(rc, 0); assert "\x1b" not in out and "a b??[31mc" in out, out
        eq(l.run("clean", "-y", d)[0], 0); assert not there(d, "target")

def one(t):
    try: t(); return True, f"ok   {t.__name__}"
    except Exception as e: return False, f"FAIL {t.__name__}\n{traceback.format_exc() if not isinstance(e, AssertionError) else ''}     {e}"

if sys.argv[2:]: tests = [t for t in tests if t.__name__ in sys.argv[2:]]
with ThreadPoolExecutor(6) as pool: results = list(pool.map(one, tests))
for _, line in results: print(line)
print(f"{sum(ok for ok, _ in results)}/{len(tests)} passed"); sys.exit(0 if all(ok for ok, _ in results) else 1)
