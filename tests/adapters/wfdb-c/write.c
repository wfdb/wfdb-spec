/*
 * Write a record or annotation file with WFDB C.
 *
 * Usage:
 *   write < INPUT
 *
 * Run it in the directory to write to. adapter.py converts input.json to
 * INPUT, which has one item per line, with fields separated by tabs, and
 * with \\, \t and \n escaped in text:
 *
 *   R  NAME  FREQ  [BASE]          record name, frequency, base time and date
 *   S  FILE  FORMAT  GAIN  BASELINE  UNITS  NAME     one per signal
 *   C  TEXT                        one per comment
 *   V  SAMPLE...                   one per frame, I for an invalid sample
 *
 *   A  RECORD  ANNOTATOR
 *   N  TIME  TYPE  SUBTYPE  CHANNEL  NUMBER  [AUX]   one per annotation
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wfdb/wfdb.h>

#define MAXSIG 32
#define MAXCOMMENTS 64

static char *next(char **p) {
    char *s = *p, *t;
    if (!s) return NULL;
    t = strchr(s, '\t');
    if (t) { *t = '\0'; *p = t + 1; } else *p = NULL;
    /* Unescape \\, \t and \n */
    char *r = s, *w = s;
    for (; *r; r++) {
        if (*r == '\\' && r[1]) {
            r++;
            *w++ = *r == 'n' ? '\n' : *r == 't' ? '\t' : *r;
        } else *w++ = *r;
    }
    *w = '\0';
    return s;
}

static char *copy(const char *s) {
    char *c = malloc(strlen(s) + 1);
    strcpy(c, s);
    return c;
}

int main(void) {
    static char line[1 << 16];
    WFDB_Siginfo si[MAXSIG];
    WFDB_Sample v[MAXSIG];
    char *record = NULL, *comments[MAXCOMMENTS];
    int nsig = 0, ncomments = 0, opened = 0, annotations = 0;

    while (fgets(line, sizeof line, stdin)) {
        char *p = line, *kind;
        line[strcspn(line, "\n")] = '\0';
        kind = next(&p);
        if (strcmp(kind, "R") == 0) {
            char *base;
            record = copy(next(&p));
            if (setsampfreq(atof(next(&p))) < 0) return 1;
            base = next(&p);
            if (base && *base && setbasetime(base) < 0) return 1;
        } else if (strcmp(kind, "S") == 0) {
            WFDB_Siginfo *s = &si[nsig];
            memset(s, 0, sizeof *s);
            s->fname = copy(next(&p));
            s->fmt = atoi(next(&p));
            s->gain = atof(next(&p));
            s->baseline = atoi(next(&p));
            s->units = copy(next(&p));
            s->desc = copy(next(&p));
            s->spf = 1;
            s->group = nsig && strcmp(s->fname, si[nsig - 1].fname) == 0
                ? si[nsig - 1].group
                : (nsig ? si[nsig - 1].group + 1 : 0);
            nsig++;
        } else if (strcmp(kind, "C") == 0) {
            comments[ncomments++] = copy(next(&p));
        } else if (strcmp(kind, "V") == 0) {
            int i;
            if (!opened) {
                if (osigfopen(si, nsig) != nsig) return 1;
                opened = 1;
            }
            for (i = 0; i < nsig; i++) {
                char *x = next(&p);
                v[i] = strcmp(x, "I") == 0 ? WFDB_INVALID_SAMPLE : atoi(x);
            }
            if (putvec(v) < 0) return 1;
        } else if (strcmp(kind, "A") == 0) {
            WFDB_Anninfo ai;
            record = copy(next(&p));
            ai.name = copy(next(&p));
            ai.stat = WFDB_WRITE;
            if (annopen(record, &ai, 1) < 0) return 1;
            annotations = 1;
        } else if (strcmp(kind, "N") == 0) {
            WFDB_Annotation a;
            static unsigned char aux[256];
            char *text;
            a.time = atol(next(&p));
            a.anntyp = atoi(next(&p));
            a.subtyp = atoi(next(&p));
            a.chan = atoi(next(&p));
            a.num = atoi(next(&p));
            text = next(&p);
            if (text && *text) {
                aux[0] = (unsigned char)strlen(text);
                memcpy(aux + 1, text, aux[0]);
                a.aux = aux;
            } else a.aux = NULL;
            if (putann(0, &a) < 0) return 1;
        }
    }
    if (!annotations) {
        if (!opened && nsig && osigfopen(si, nsig) != nsig) return 1;
        if (newheader(record) < 0) return 1;
        for (int i = 0; i < ncomments; i++)
            if (putinfo(comments[i]) < 0) return 1;
    }
    wfdbquit();
    return 0;
}
