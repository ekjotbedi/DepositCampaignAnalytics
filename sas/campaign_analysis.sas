/* Repeats the main checks of the Python project in SAS.
   Input: outputs/contacts_for_sas.csv (one row per client).
   Change the path below to where you uploaded the file. */

%let path = /home/your_user_id/contacts_for_sas.csv;
%let cap  = 6;

/* 1. Load the file and look at it */
proc import datafile="&path" out=contacts dbms=csv replace;
    guessingrows=max;
run;

proc contents data=contacts; run;

proc means data=contacts n nmiss mean min max;
    var age calls_made previous_contacts subscribed policy_rate;
run;

/* 2. Headline numbers with PROC SQL */
proc sql;
    title "Campaign totals";
    select count(*)                          as clients     format=comma10.,
           sum(calls_made)                   as calls       format=comma10.,
           sum(subscribed)                   as deposits    format=comma10.,
           mean(subscribed)                  as conversion  format=percent8.1
    from contacts;

    title "Effect of stopping at &cap calls";
    select sum(max(calls_made - &cap, 0)) / sum(calls_made)          as calls_saved   format=percent8.1,
           sum(subscribed * (calls_made <= &cap)) / sum(subscribed)  as deposits_kept format=percent8.1
    from contacts;
quit;
title;

/* 3. Does channel matter? Chi-square, then the same test inside each month */
proc freq data=contacts;
    tables channel*subscribed / chisq nopercent nocol;
run;

proc freq data=contacts;
    tables month_start*channel*subscribed / cmh noprint;
run;

/* 4. Conversion by job */
proc sgplot data=contacts;
    vbar job / response=subscribed stat=mean categoryorder=respdesc;
    yaxis label="Conversion rate" valuesformat=percent8.0;
    xaxis label="Job";
run;

/* 5. Propensity model: train on the first 80% by date, test on the last 20% */
data train test;
    set contacts;
    if contact_id <= 32940 then output train;
    else output test;
run;

proc logistic data=train;
    class job marital education housing loan channel day_of_week previous_outcome / param=ref;
    model subscribed(event='1') = age previous_contacts job marital education
                                  housing loan channel day_of_week previous_outcome;
    score data=test out=scored fitstat;   /* AUC on the test rows */
run;
