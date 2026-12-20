/*
 * Print what WFDB C reads from a record, as JSON.
 *
 * Usage:
 *   dump RECORD            the header fields, info strings and samples
 *   dump RECORD ANNOTATOR  the annotations, time resolution and types
 *
 * Records are found using the WFDB path, so run it with WFDB=. in the
 * directory of the record. adapter.py converts the output to the form
 * that tests/report.py expects.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wfdb/wfdb.h>
#include <wfdb/ecgcodes.h>

static void jstr(const char *s) {
    if (!s) { printf("null"); return; }
    putchar('"');
    for (; *s; s++) {
        if (*s == '"' || *s == '\\') printf("\\%c", *s);
        else if ((unsigned char)*s < 32) printf("\\u%04x", *s);
        else putchar(*s);
    }
    putchar('"');
}

int main(int argc, char **argv) {
    char *rec = argv[1];
    int i, n;
    if (argc > 2) {                       /* annotations */
        WFDB_Anninfo ai = { argv[2], WFDB_READ };
        WFDB_Annotation a;
        char *mnemonic[ACMAX + 1], *description[ACMAX + 1];
        /* Save the standard types, to find those the file redefines. */
        for (i = 1; i <= ACMAX; i++) {
            mnemonic[i] = annstr(i) ? strdup(annstr(i)) : NULL;
            description[i] = anndesc(i) ? strdup(anndesc(i)) : NULL;
        }
        if (annopen(rec, &ai, 1) < 0) return 1;
        setiafreq(0, getiaorigfreq(0) > 0 ? getiaorigfreq(0) : sampfreq(rec));
        printf("{\"time_resolution\": %.12g, \"custom_types\": [",
               getiaorigfreq(0));
        for (i = 1, n = 0; i <= ACMAX; i++) {
            const char *m = annstr(i), *d = anndesc(i);
            if (strcmp(m ? m : "", mnemonic[i] ? mnemonic[i] : "") == 0 &&
                strcmp(d ? d : "", description[i] ? description[i] : "") == 0)
                continue;
            printf("%s[%d, ", n++ ? ", " : "", i); jstr(m);
            printf(", "); jstr(d); printf("]");
        }
        printf("], \"annotations\": [");
        n = 0;
        while (getann(0, &a) == 0) {
            printf("%s{\"time\": %lld, \"type\": %d, \"subtype\": %d, "
                   "\"channel\": %d, \"number\": %d, \"aux\": ",
                   n++ ? ", " : "", (long long)a.time, a.anntyp, a.subtyp,
                   a.chan, a.num);
            if (a.aux) { char buf[256]; memcpy(buf, a.aux + 1, a.aux[0]);
                         buf[a.aux[0]] = 0; jstr(buf); }
            else printf("null");
            printf("}");
        }
        printf("]}\n");
        wfdbquit();
        return 0;
    }
    int nsig = isigopen(rec, NULL, 0);
    if (nsig < 0) return 1;
    WFDB_Siginfo *si = calloc(nsig ? nsig : 1, sizeof *si);
    if (nsig) isigopen(rec, si, nsig);
    double fs = sampfreq(NULL);
    long long nframes = (long long)strtim("e");
    printf("{\"fs\": %.12g, \"counter_frequency\": %.12g, "
           "\"base_counter\": %.12g, \"base\": ",
           fs, getcfreq(), getbasecount());
    jstr(mstimstr(0L));
    setgvmode(WFDB_HIGHRES);
    printf(", \"nsamp\": %lld, \"comments\": [", nframes);
    char *info; n = 0;
    while ((info = getinfo(n ? NULL : rec)) != NULL) {
        printf("%s", n++ ? ", " : ""); jstr(info);
    }
    printf("], \"signals\": [");
    for (i = 0; i < nsig; i++) {
        printf("%s{\"file_name\": ", i ? ", " : ""); jstr(si[i].fname);
        printf(", \"description\": "); jstr(si[i].desc);
        printf(", \"units\": "); jstr(si[i].units);
        printf(", \"adc_gain\": %.12g, \"baseline\": %d, \"adc_resolution\": %d, "
               "\"adc_zero\": %d, \"initial_value\": %d, \"checksum\": %d, "
               "\"block_size\": %d, \"format\": %d, \"samples_per_frame\": %d}",
               si[i].gain, si[i].baseline, si[i].adcres, si[i].adczero,
               si[i].initval, si[i].cksum, si[i].bsize, si[i].fmt, si[i].spf);
    }
    printf("], \"samples\": [");
    /* Read the number of frames, or to the end of the signal files if the
       record does not give it. */
    if (nsig) {
        int total = 0;
        for (i = 0; i < nsig; i++) total += si[i].spf;
        WFDB_Sample *v = malloc(total * sizeof *v);
        char **out = calloc(nsig, sizeof *out);
        size_t *len = calloc(nsig, sizeof *len);
        FILE **f = calloc(nsig, sizeof *f);
        for (i = 0; i < nsig; i++) f[i] = open_memstream(&out[i], &len[i]);
        for (long long t = 0; (nframes <= 0 || t < nframes) && getframe(v) >= 0;
             t++) {
            int k = 0;
            for (i = 0; i < nsig; i++)
                for (int j = 0; j < si[i].spf; j++, k++) {
                    if (ftell(f[i])) fputs(", ", f[i]);
                    if (v[k] == WFDB_INVALID_SAMPLE) fputs("null", f[i]);
                    else fprintf(f[i], "%d", v[k]);
                }
        }
        for (i = 0; i < nsig; i++) {
            fclose(f[i]);
            printf("%s[%s]", i ? ", " : "", out[i]);
        }
    }
    printf("]}\n");
    wfdbquit();
    return 0;
}
